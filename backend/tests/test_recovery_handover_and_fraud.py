from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from app.models.audit_models import HandoverEvent, HandoverToken
from app.models.auth_models import Campus, CustodianAssignment, LocationZone, Role, User, UserRole
from app.security.crypto import hash_password
from tests.conftest import csrf_headers, login_user, register_and_login


def _provision_custodian(db_session, email: str, campus_code: str = "EEC-MAIN") -> User:
    campus = db_session.scalar(select(Campus).where(Campus.code == campus_code))
    cust_role = db_session.scalar(select(Role).where(Role.name == "custodian"))
    user = User(
        email=email,
        full_name="Authorized Custodian",
        password_hash=hash_password("StrongPass!123"),
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    db_session.add(UserRole(user_id=user.id, role_id=cust_role.id))
    db_session.add(CustodianAssignment(user_id=user.id, campus_id=campus.id, badge_number="EEC-007"))
    db_session.commit()
    return user


def test_full_recovery_conflicting_claims_and_token_reuse_rejection(client, db_session):
    _provision_custodian(db_session, "custodian_flow@eec.example.com")
    campus = db_session.scalar(select(Campus).where(Campus.code == "EEC-MAIN"))
    zone = db_session.scalar(select(LocationZone).where(LocationZone.campus_id == campus.id))

    # 1. Finder logs found backpack with private proof
    register_and_login(client, "finder_flow@eec.example.com", "Finder Flow")
    found_res = client.post(
        "/api/v1/found-reports",
        headers=csrf_headers(client),
        json={
            "campus_id": str(campus.id),
            "zone_id": str(zone.id),
            "category": "bags",
            "item_name": "Matte Black Wildcraft Backpack",
            "public_description": "Black 28L laptop backpack found near library",
            "colour": "Black",
            "brand": "Wildcraft",
            "approx_found_at": datetime.now(timezone.utc).isoformat(),
            "desk_location": "Library Help Desk",
            "private_distinguishing_details": {
                "unique_characteristic": "Red iron-on anime keychain in front pocket",
                "internal_feature": "Contains IEEE membership card",
            },
        },
    )
    assert found_res.status_code == 201
    found_id = found_res.json()["id"]

    # 2. Custodian confirms physical custody
    login_user(client, "custodian_flow@eec.example.com")
    cust_res = client.post(f"/api/v1/custodian/found-items/{found_id}/confirm-custody", headers=csrf_headers(client))
    assert cust_res.status_code == 200
    assert cust_res.json()["custody_status"] == "in_custodian_possession"

    # 3. True owner submits claim
    register_and_login(client, "owner_flow@eec.example.com", "True Owner")
    lost_res = client.post(
        "/api/v1/lost-reports",
        headers=csrf_headers(client),
        json={
            "campus_id": str(campus.id),
            "zone_id": str(zone.id),
            "category": "bags",
            "item_name": "Black Wildcraft Backpack",
            "public_description": "Lost my matte black Wildcraft backpack near library",
            "colour": "Black",
            "brand": "Wildcraft",
            "approx_lost_at": (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat(),
            "consent_given": True,
        },
    )
    lost_id = lost_res.json()["id"]
    matches = client.get(f"/api/v1/matches?lost_report_id={lost_id}").json()
    top_match = next(m for m in matches if m["found_report_id"] == found_id)

    claim_owner = client.post(
        "/api/v1/claims",
        headers=csrf_headers(client),
        json={
            "found_report_id": found_id,
            "lost_report_id": lost_id,
            "match_id": top_match["id"],
            "answers": {
                "unique_characteristic": "Red iron-on anime keychain in front pocket",
                "internal_feature": "IEEE membership card inside sleeve",
            },
        },
    )
    assert claim_owner.status_code == 201
    owner_claim_id = claim_owner.json()["id"]
    # Claimant must NOT see hidden comparison scores
    assert "comparison_score_internal" not in claim_owner.text

    # 4. Rival claimant submits wrong claim (triggers COMPETING_CLAIMS_ON_ITEM rule!)
    register_and_login(client, "rival_flow@eec.example.com", "Rival Claimant")
    claim_rival = client.post(
        "/api/v1/claims",
        headers=csrf_headers(client),
        json={
            "found_report_id": found_id,
            "answers": {"unique_characteristic": "Yellow sticker on top"},
        },
    )
    assert claim_rival.status_code == 201
    rival_claim_id = claim_rival.json()["id"]

    # 5. Custodian inspects both claims and fraud assessment
    login_user(client, "custodian_flow@eec.example.com")
    detail_owner = client.get(f"/api/v1/custodian/claims/{owner_claim_id}").json()
    assert detail_owner["verification_attempts"][0]["comparison_score_internal"] > 50.0
    fa_rival = client.get(f"/api/v1/fraud-assessments/{rival_claim_id}").json()
    assert any(r["rule_code"] == "COMPETING_CLAIMS_ON_ITEM" for r in fa_rival["triggered_rules_json"])

    # Approve rightful owner claim -> auto-rejects rival & reserves item
    approve_res = client.post(
        f"/api/v1/custodian/claims/{owner_claim_id}/decision",
        headers=csrf_headers(client),
        json={"decision": "approved", "reason": "Private keychain and IEEE card match ground truth."},
    )
    assert approve_res.status_code == 200
    assert approve_res.json()["status"] == "approved"

    # Conflicting approval attempt on rival claim must be rejected
    conflict_res = client.post(
        f"/api/v1/custodian/claims/{rival_claim_id}/decision",
        headers=csrf_headers(client),
        json={"decision": "approved", "reason": "Attempt conflicting approval"},
    )
    assert conflict_res.status_code in (400, 409)

    # 6. Owner fetches single-use QR pass
    login_user(client, "owner_flow@eec.example.com")
    pass_res = client.get(f"/api/v1/handover/claim/{owner_claim_id}")
    assert pass_res.status_code == 200
    short_code = pass_res.json()["short_code"]
    assert short_code.startswith("FB-")
    assert pass_res.json()["qr_image_data_url"].startswith("data:image/png;base64,")

    # Unauthorized regular user cannot verify handover
    login_user(client, "rival_flow@eec.example.com")
    unauth_verify = client.post(
        "/api/v1/handover/verify",
        headers=csrf_headers(client),
        json={"code_or_token": short_code},
    )
    assert unauth_verify.status_code == 403

    # 7. Custodian verifies single-use code -> marks item returned
    login_user(client, "custodian_flow@eec.example.com")
    verify_res = client.post(
        "/api/v1/handover/verify",
        headers=csrf_headers(client),
        json={"code_or_token": short_code, "notes": "Student ID verified"},
    )
    assert verify_res.status_code == 200
    assert "audit_event_hash" in verify_res.json()

    # 8. Token reuse MUST be rejected
    reuse_res = client.post(
        "/api/v1/handover/verify",
        headers=csrf_headers(client),
        json={"code_or_token": short_code},
    )
    assert reuse_res.status_code == 409

    # 9. Verify tamper-evident HandoverEvent chain & real DB analytics
    events = db_session.query(HandoverEvent).order_by(HandoverEvent.created_at.asc()).all()
    assert len(events) >= 3
    analytics = client.get("/api/v1/analytics/overview").json()
    assert analytics["summary"]["recovered_items"] >= 1


def test_expired_handover_token_rejected(client, db_session):
    _provision_custodian(db_session, "custodian_exp@eec.example.com")
    campus = db_session.scalar(select(Campus).where(Campus.code == "EEC-MAIN"))
    zone = db_session.scalar(select(LocationZone).where(LocationZone.campus_id == campus.id))

    register_and_login(client, "finder_exp@eec.example.com", "Finder Exp")
    f_res = client.post(
        "/api/v1/found-reports",
        headers=csrf_headers(client),
        json={
            "campus_id": str(campus.id),
            "zone_id": str(zone.id),
            "category": "keys",
            "item_name": "Dorm Key Set",
            "public_description": "Two brass keys on blue lanyard",
            "colour": "Blue",
            "approx_found_at": datetime.now(timezone.utc).isoformat(),
            "desk_location": "Main Security Desk",
        },
    )
    found_id = f_res.json()["id"]

    register_and_login(client, "owner_exp@eec.example.com", "Owner Exp")
    c_res = client.post(
        "/api/v1/claims",
        headers=csrf_headers(client),
        json={"found_report_id": found_id, "answers": {"unique_characteristic": "Brass key #402"}},
    )
    claim_id = c_res.json()["id"]

    login_user(client, "custodian_exp@eec.example.com")
    app_res = client.post(
        f"/api/v1/custodian/claims/{claim_id}/decision",
        headers=csrf_headers(client),
        json={"decision": "approved", "reason": "Verified key room number"},
    )
    short_code = app_res.json()["handover"]["short_code"]

    # Expire token in DB
    import uuid
    ht = db_session.scalar(select(HandoverToken).where(HandoverToken.claim_id == uuid.UUID(claim_id)))
    ht.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.commit()

    verify_exp = client.post(
        "/api/v1/handover/verify",
        headers=csrf_headers(client),
        json={"code_or_token": short_code},
    )
    assert verify_exp.status_code == 410
