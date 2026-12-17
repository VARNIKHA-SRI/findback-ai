import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from app.api.reports import _serialize_lost_report, serialize_found_report_public
from app.core.database import get_db
from app.matching.engine import recompute_matches_for_lost_report
from app.models.auth_models import User
from app.models.domain_models import FoundReport, LostReport, Match
from app.schemas.schemas import MatchComponentResponse, MatchResponse
from app.security.auth import get_current_user, get_custodian_campus_ids, get_user_role_names


router = APIRouter(tags=["matches"])


def _serialize_match(db: Session, match: Match, include_lost: bool = False) -> MatchResponse:
    found = db.get(FoundReport, match.found_report_id)
    lost = db.get(LostReport, match.lost_report_id) if include_lost else None
    comps = [
        MatchComponentResponse(
            component_name=c.component_name,
            raw_score=c.raw_score,
            weight_configured=c.weight_configured,
            weight_effective=c.weight_effective,
            weighted_contribution=c.weighted_contribution,
            is_available=c.is_available,
            details_json=c.details_json,
        )
        for c in match.components
    ]
    return MatchResponse(
        id=match.id,
        lost_report_id=match.lost_report_id,
        found_report_id=match.found_report_id,
        overall_score=match.overall_score,
        band=match.band,
        available_signals=match.available_signals,
        missing_signals=match.missing_signals,
        explanation_text=match.explanation_text,
        model_version=match.model_version,
        is_stale=match.is_stale,
        computed_at=match.computed_at,
        found_summary=serialize_found_report_public(db, found) if found else None,
        lost_summary=_serialize_lost_report(db, lost) if lost else None,
        components=comps,
    )


@router.get("/matches", response_model=list[MatchResponse])
def list_matches(
    lost_report_id: uuid.UUID | None = Query(default=None),
    band: str | None = Query(default=None),
    min_score: float = Query(default=0.0, ge=0.0, le=100.0),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = set(get_user_role_names(user))
    stmt = (
        select(Match)
        .options(joinedload(Match.components))
        .join(LostReport, Match.lost_report_id == LostReport.id)
        .where(Match.is_active.is_(True), Match.overall_score >= min_score)
    )

    if lost_report_id:
        lost = db.get(LostReport, lost_report_id)
        if not lost:
            raise HTTPException(status_code=404, detail="Lost report not found.")
        if lost.user_id != user.id and "admin" not in roles:
            if "custodian" in roles and lost.campus_id in get_custodian_campus_ids(db, user.id):
                pass
            else:
                raise HTTPException(status_code=403, detail="Not authorized to view matches for this report.")
        stmt = stmt.where(Match.lost_report_id == lost_report_id)
    elif not roles.intersection({"custodian", "admin"}):
        stmt = stmt.where(LostReport.user_id == user.id)
    elif "custodian" in roles and "admin" not in roles:
        campuses = get_custodian_campus_ids(db, user.id)
        stmt = stmt.where(LostReport.campus_id.in_(campuses))

    if band:
        stmt = stmt.where(Match.band == band)

    rows = db.scalars(stmt.order_by(Match.overall_score.desc()).offset(offset).limit(limit)).unique().all()
    return [_serialize_match(db, m, include_lost=True) for m in rows]


@router.get("/matches/{match_id}", response_model=MatchResponse)
def get_match_detail(
    match_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    match = db.scalar(
        select(Match).options(joinedload(Match.components)).where(Match.id == match_id)
    )
    if not match:
        raise HTTPException(status_code=404, detail="Match not found.")

    lost = db.get(LostReport, match.lost_report_id)
    roles = set(get_user_role_names(user))
    if lost and lost.user_id != user.id and "admin" not in roles:
        if "custodian" in roles and lost.campus_id in get_custodian_campus_ids(db, user.id):
            pass
        else:
            raise HTTPException(status_code=403, detail="Not authorized to inspect this match.")

    return _serialize_match(db, match, include_lost=True)


@router.post("/matches/recompute/{lost_report_id}", response_model=list[MatchResponse])
def trigger_recompute(
    lost_report_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lost = db.get(LostReport, lost_report_id)
    if not lost:
        raise HTTPException(status_code=404, detail="Lost report not found.")
    roles = set(get_user_role_names(user))
    if lost.user_id != user.id and not roles.intersection({"custodian", "admin"}):
        raise HTTPException(status_code=403, detail="Not authorized to recompute matches for this report.")

    recompute_matches_for_lost_report(db, lost_report_id)
    db.commit()
    loaded = db.scalars(
        select(Match).options(joinedload(Match.components)).where(Match.lost_report_id == lost_report_id).order_by(Match.overall_score.desc())
    ).unique().all()
    return [_serialize_match(db, m, include_lost=True) for m in loaded]
