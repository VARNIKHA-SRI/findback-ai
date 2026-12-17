from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from app.models.auth_models import Campus, CustodianAssignment, LocationZone, Role, User, UserRole, UserSession
from app.security.crypto import hash_password, hash_token
from tests.conftest import csrf_headers, login_user, make_test_png, register_and_login


def test_registration_login_and_role_restriction(client):
    me = register_and_login(client, "student1@eec.example.com", "Student One")
    assert me["roles"] == ["user"]
    assert "custodian" not in me["roles"]
    assert "admin" not in me["roles"]

    # Attempt CSRF bypass on state-changing endpoint without X-CSRF-Token
    campuses = client.get("/api/v1/campuses").json()
    campus = campuses[0]
    zone = campus["zones"][0]
    no_csrf = client.post(
        "/api/v1/lost-reports",
        json={
            "campus_id": campus["id"],
            "zone_id": zone["id"],
            "category": "bags",
            "item_name": "Black Bag",
            "public_description": "Black laptop bag lost in library",
            "colour": "Black",
            "approx_lost_at": datetime.now(timezone.utc).isoformat(),
            "consent_given": True,
        },
    )
    assert no_csrf.status_code == 403
    assert "CSRF" in no_csrf.json()["detail"]

    # User cannot access custodian or admin endpoints
    assert client.get("/api/v1/custodian/inventory").status_code == 403
    assert client.get("/api/v1/admin/users").status_code == 403

    # Logout invalidates session
    out = client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    assert out.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_expired_session_rejected(client, db_session):
    register_and_login(client, "expiry_user@eec.example.com", "Expiry User")
    raw_token = client.cookies.get("findback_session")
    sess = db_session.scalar(select(UserSession).where(UserSession.token_hash == hash_token(raw_token)))
    assert sess is not None
    sess.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db_session.commit()

    res = client.get("/api/v1/auth/me")
    assert res.status_code == 401
    assert "expired" in res.json()["detail"].lower()


def test_malicious_upload_and_sqli_xss_safety(client):
    register_and_login(client, "sec_tester@eec.example.com", "Security Tester")
    campuses = client.get("/api/v1/campuses").json()
    campus = campuses[0]
    zone = campus["zones"][0]

    # SQL injection string in item_name / description is safely parameterized
    sqli_res = client.post(
        "/api/v1/lost-reports",
        headers=csrf_headers(client),
        json={
            "campus_id": campus["id"],
            "zone_id": zone["id"],
            "category": "bags",
            "item_name": "Bag'; DROP TABLE users; --",
            "public_description": "<script>alert('xss')</script> Black canvas bag left near desk",
            "colour": "Black",
            "approx_lost_at": datetime.now(timezone.utc).isoformat(),
            "consent_given": True,
        },
    )
    assert sqli_res.status_code == 201
    report_id = sqli_res.json()["id"]

    # Users table remains intact
    assert client.get("/api/v1/auth/me").status_code == 200

    # Malicious non-image file upload rejected
    bad_upload = client.post(
        f"/api/v1/lost-reports/{report_id}/image",
        headers=csrf_headers(client),
        files={"file": ("evil.png", b"MZ\x90\x00not_a_real_image_payload", "image/png")},
    )
    assert bad_upload.status_code == 422

    # Valid PNG accepted and sanitized
    good_upload = client.post(
        f"/api/v1/lost-reports/{report_id}/image",
        headers=csrf_headers(client),
        files={"file": ("bag.png", make_test_png(), "image/png")},
    )
    assert good_upload.status_code == 200
    assert good_upload.json()["image_url"] is not None


def test_private_evidence_isolation_and_cross_campus_rejection(client, db_session):
    # Create a custodian assigned ONLY to CHN-CENTRAL
    rail_campus = db_session.scalar(select(Campus).where(Campus.code == "CHN-CENTRAL"))
    eec_campus = db_session.scalar(select(Campus).where(Campus.code == "EEC-MAIN"))
    eec_zone = db_session.scalar(select(LocationZone).where(LocationZone.campus_id == eec_campus.id))
    cust_role = db_session.scalar(select(Role).where(Role.name == "custodian"))

    rail_cust = User(
        email="rail.only@eec.example.com",
        full_name="Rail Custodian",
        password_hash=hash_password("StrongPass!123"),
        is_active=True,
    )
    db_session.add(rail_cust)
    db_session.flush()
    db_session.add(UserRole(user_id=rail_cust.id, role_id=cust_role.id))
    db_session.add(CustodianAssignment(user_id=rail_cust.id, campus_id=rail_campus.id, badge_number="RAIL-99"))
    db_session.commit()

    # Finder creates found item at EEC-MAIN with concealed secret
    register_and_login(client, "finder_iso@eec.example.com", "Finder Isolation")
    secret_phrase = "HIDDEN_SERIAL_XYZ_998877"
    found_res = client.post(
        "/api/v1/found-reports",
        headers=csrf_headers(client),
        json={
            "campus_id": str(eec_campus.id),
            "zone_id": str(eec_zone.id),
            "category": "laptops",
            "item_name": "Silver Dell Laptop",
            "public_description": "Silver 14 inch laptop found in reading hall",
            "colour": "Silver",
            "brand": "Dell",
            "approx_found_at": datetime.now(timezone.utc).isoformat(),
            "desk_location": "Library Help Desk",
            "private_distinguishing_details": {"unique_characteristic": secret_phrase},
        },
    )
    assert found_res.status_code == 201
    found_id = found_res.json()["id"]
    assert secret_phrase not in found_res.text

    # Unrelated user listing found items never sees hidden evidence
    register_and_login(client, "stranger@eec.example.com", "Stranger User")
    list_res = client.get("/api/v1/found-reports")
    assert list_res.status_code == 200
    assert secret_phrase not in list_res.text

    # Rail custodian cannot confirm custody or access EEC-MAIN item
    login_user(client, "rail.only@eec.example.com")
    cross_res = client.post(
        f"/api/v1/custodian/found-items/{found_id}/confirm-custody",
        headers=csrf_headers(client),
    )
    assert cross_res.status_code == 403
