import uuid
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from app.core.database import get_db
from app.models.auth_models import Campus, LocationZone, User
from app.schemas.schemas import CampusCreateRequest, CampusResponse, ZoneCreateRequest, ZoneResponse
from app.security.auth import record_audit_log, require_roles


router = APIRouter(tags=["campuses", "zones"])


@router.get("/campuses", response_model=list[CampusResponse])
def list_campuses(db: Session = Depends(get_db)):
    campuses = db.scalars(
        select(Campus)
        .options(joinedload(Campus.zones))
        .where(Campus.is_active.is_(True))
        .order_by(Campus.name)
    ).unique().all()
    return campuses


@router.post("/campuses", response_model=CampusResponse, status_code=status.HTTP_201_CREATED)
def create_campus(
    payload: CampusCreateRequest,
    request: Request,
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    code = payload.code.strip().upper()
    if db.scalar(select(Campus).where(Campus.code == code)):
        raise HTTPException(status_code=409, detail="Campus code already exists.")

    campus = Campus(
        code=code,
        name=payload.name.strip(),
        venue_type=payload.venue_type.strip(),
        city=payload.city.strip(),
        address_summary=payload.address_summary.strip(),
    )
    db.add(campus)
    db.flush()
    record_audit_log(
        db,
        actor_user_id=admin_user.id,
        action="campus_created",
        resource_type="campus",
        resource_id=str(campus.id),
        campus_id=campus.id,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    db.commit()
    db.refresh(campus)
    return campus


@router.get("/zones", response_model=list[ZoneResponse])
def list_zones(campus_id: uuid.UUID | None = None, db: Session = Depends(get_db)):
    stmt = select(LocationZone).where(LocationZone.is_active.is_(True))
    if campus_id:
        stmt = stmt.where(LocationZone.campus_id == campus_id)
    return db.scalars(stmt.order_by(LocationZone.name)).all()


@router.post("/campuses/{campus_id}/zones", response_model=ZoneResponse, status_code=status.HTTP_201_CREATED)
def create_zone(
    campus_id: uuid.UUID,
    payload: ZoneCreateRequest,
    request: Request,
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    campus = db.get(Campus, campus_id)
    if not campus:
        raise HTTPException(status_code=404, detail="Campus not found.")
    code = payload.code.strip().upper()
    if db.scalar(select(LocationZone).where(LocationZone.campus_id == campus_id, LocationZone.code == code)):
        raise HTTPException(status_code=409, detail="Zone code already exists in this campus.")

    zone = LocationZone(
        campus_id=campus_id,
        code=code,
        name=payload.name.strip(),
        zone_type=payload.zone_type.strip(),
        adjacent_zone_codes=[c.strip().upper() for c in payload.adjacent_zone_codes],
        approx_lat=payload.approx_lat,
        approx_lng=payload.approx_lng,
        custody_desk_name=payload.custody_desk_name.strip(),
    )
    db.add(zone)
    db.flush()
    record_audit_log(
        db,
        actor_user_id=admin_user.id,
        action="zone_created",
        resource_type="location_zone",
        resource_id=str(zone.id),
        campus_id=campus_id,
        correlation_id=getattr(request.state, "correlation_id", None),
    )
    db.commit()
    db.refresh(zone)
    return zone
