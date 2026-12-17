from datetime import datetime, timedelta, timezone
import io
import os
from PIL import Image, ImageDraw
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.matching.engine import recompute_matches_for_found_report, recompute_matches_for_lost_report
from app.models.auth_models import Campus, CustodianAssignment, LocationZone, Role, User, UserRole
from app.models.domain_models import FoundReport, ItemImage, LostReport, PrivateItemEvidence
from app.security.crypto import hash_password
from app.security.storage import save_private_object
from app.services.seed_service import ensure_base_seed
from app.verification.service import encrypt_private_evidence
from app.vision.processor import validate_and_process_image


DEMO_PASSWORD = os.environ.get("FINDBACK_DEMO_PASSWORD", "FindBackDemo!2026")


def _create_synthetic_item_image(bg_rgb: tuple[int, int, int], accent_rgb: tuple[int, int, int], shape: str = "backpack") -> bytes:
    img = Image.new("RGB", (320, 320), (242, 245, 250))
    draw = ImageDraw.Draw(img)
    if shape == "backpack":
        draw.rounded_rectangle([85, 70, 235, 265], radius=28, fill=bg_rgb, outline=(30, 35, 45), width=4)
        draw.rounded_rectangle([105, 165, 215, 245], radius=14, fill=accent_rgb, outline=(40, 45, 55), width=2)
        draw.arc([125, 42, 195, 95], start=180, end=360, fill=bg_rgb, width=8)
    elif shape == "phone":
        draw.rounded_rectangle([105, 50, 215, 270], radius=18, fill=bg_rgb, outline=(30, 35, 45), width=4)
        draw.rectangle([115, 70, 205, 245], fill=accent_rgb)
    elif shape == "wallet":
        draw.rounded_rectangle([65, 105, 255, 225], radius=14, fill=bg_rgb, outline=(30, 35, 45), width=4)
        draw.line([65, 145, 255, 145], fill=accent_rgb, width=4)
    else:
        draw.ellipse([75, 75, 245, 245], fill=bg_rgb, outline=accent_rgb, width=6)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _upsert_demo_user(db: Session, email: str, full_name: str, role_names: list[str]) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if not user:
        user = User(
            email=email,
            full_name=full_name,
            password_hash=hash_password(DEMO_PASSWORD),
            contact_preference="in_app",
            is_active=True,
            is_verified=True,
            is_demo=True,
        )
        db.add(user)
        db.flush()
    for rname in role_names:
        role = db.scalar(select(Role).where(Role.name == rname))
        if role:
            exists = db.scalar(select(UserRole).where(UserRole.user_id == user.id, UserRole.role_id == role.id))
            if not exists:
                db.add(UserRole(user_id=user.id, role_id=role.id))
    return user


def seed_demo_environment(db: Session) -> dict:
    settings = get_settings()
    if not settings.DEMO_MODE_ENABLED:
        raise RuntimeError("Demo seeding is disabled when DEMO_MODE_ENABLED=false.")

    campus = ensure_base_seed(db)
    rail_campus = db.scalar(select(Campus).where(Campus.code == "CHN-CENTRAL"))
    zones = {z.code: z for z in db.scalars(select(LocationZone).where(LocationZone.campus_id == campus.id)).all()}

    student = _upsert_demo_user(db, "arjun.demo@eec.edu.in", "Arjun Krishnan (Demo Student)", ["user"])
    finder = _upsert_demo_user(db, "priya.demo@eec.edu.in", "Priya Sundar (Demo Finder)", ["user"])
    rival = _upsert_demo_user(db, "vikram.demo@eec.edu.in", "Vikram Rao (Demo Claimant)", ["user"])
    custodian = _upsert_demo_user(db, "custodian.demo@eec.edu.in", "Suresh Babu (EEC Custodian)", ["user", "custodian"])
    rail_custodian = _upsert_demo_user(db, "rail.custodian@findback.org", "Meena Devi (Transit Custodian)", ["user", "custodian"])
    admin = _upsert_demo_user(db, "admin.demo@eec.edu.in", "Sathiya Narayanan (Demo Admin)", ["user", "custodian", "admin"])
    db.flush()

    if not db.scalar(select(CustodianAssignment).where(CustodianAssignment.user_id == custodian.id, CustodianAssignment.campus_id == campus.id)):
        db.add(CustodianAssignment(user_id=custodian.id, campus_id=campus.id, badge_number="EEC-SEC-01", desk_name="Main Security Desk"))
    if rail_campus and not db.scalar(select(CustodianAssignment).where(CustodianAssignment.user_id == rail_custodian.id, CustodianAssignment.campus_id == rail_campus.id)):
        db.add(CustodianAssignment(user_id=rail_custodian.id, campus_id=rail_campus.id, badge_number="SR-LP-09", desk_name="Station Lost Property Office"))
    if not db.scalar(select(CustodianAssignment).where(CustodianAssignment.user_id == admin.id, CustodianAssignment.campus_id == campus.id)):
        db.add(CustodianAssignment(user_id=admin.id, campus_id=campus.id, badge_number="EEC-ADM-01", desk_name="Admin Office"))
    db.flush()

    # Check if demo items already seeded
    existing_demo_lost = db.scalar(select(LostReport).where(LostReport.is_demo.is_(True)))
    if existing_demo_lost:
        db.commit()
        return {"status": "already_seeded", "campus_code": campus.code}

    now = datetime.now(timezone.utc)

    # 1. Two visually similar black backpacks with DIFFERENT concealed private evidence
    bp_img_bytes = _create_synthetic_item_image((25, 28, 36), (42, 46, 56), shape="backpack")
    bp_proc_a = validate_and_process_image(bp_img_bytes)
    bp_proc_b = validate_and_process_image(_create_synthetic_item_image((28, 31, 40), (52, 56, 68), shape="backpack"))
    bp_proc_lost = validate_and_process_image(bp_img_bytes)

    found_bp_a = FoundReport(
        reporter_user_id=finder.id,
        campus_id=campus.id,
        zone_id=zones["LIB"].id,
        category="bags",
        item_name="Matte Black Wildcraft Laptop Backpack",
        public_description="Matte black 28L laptop backpack found near the second-floor reading hall tables with dual side mesh pockets.",
        colour="Black",
        brand="Wildcraft",
        approx_found_at=now - timedelta(hours=5),
        custody_status="in_custodian_possession",
        desk_location="Library Help Desk",
        is_demo=True,
    )
    db.add(found_bp_a)
    db.flush()
    key_a = save_private_object(bp_proc_a.sanitized_bytes, bp_proc_a.extension, prefix="found")
    db.add(ItemImage(
        found_report_id=found_bp_a.id, storage_key=key_a, mime_type=bp_proc_a.mime_type,
        file_size_bytes=len(bp_proc_a.sanitized_bytes), width=bp_proc_a.width, height=bp_proc_a.height,
        phash=bp_proc_a.phash, dhash=bp_proc_a.dhash, histogram_json=bp_proc_a.histogram,
        sha256_digest=bp_proc_a.sha256_digest, is_private=False, uploaded_by=finder.id,
    ))
    enc_a, hash_a = encrypt_private_evidence({
        "unique_characteristic": "Red iron-on anime keychain inside the small front zipper pocket",
        "internal_feature": "Contains an IEEE student membership card and silver USB-C hub in hidden sleeve",
        "visible_marking": "Small white correction-pen dot near the bottom right seam",
    })
    db.add(PrivateItemEvidence(found_report_id=found_bp_a.id, encrypted_payload=enc_a, evidence_summary_hash=hash_a, created_by=finder.id))

    found_bp_b = FoundReport(
        reporter_user_id=finder.id,
        campus_id=campus.id,
        zone_id=zones["BLK-A"].id,
        category="bags",
        item_name="Matte Black American Tourister Backpack",
        public_description="Black 28L laptop backpack with dual mesh bottle pockets left outside IT seminar hall.",
        colour="Black",
        brand="American Tourister",
        approx_found_at=now - timedelta(hours=9),
        custody_status="in_custodian_possession",
        desk_location="Main Security Desk",
        is_demo=True,
    )
    db.add(found_bp_b)
    db.flush()
    key_b = save_private_object(bp_proc_b.sanitized_bytes, bp_proc_b.extension, prefix="found")
    db.add(ItemImage(
        found_report_id=found_bp_b.id, storage_key=key_b, mime_type=bp_proc_b.mime_type,
        file_size_bytes=len(bp_proc_b.sanitized_bytes), width=bp_proc_b.width, height=bp_proc_b.height,
        phash=bp_proc_b.phash, dhash=bp_proc_b.dhash, histogram_json=bp_proc_b.histogram,
        sha256_digest=bp_proc_b.sha256_digest, is_private=False, uploaded_by=finder.id,
    ))
    enc_b, hash_b = encrypt_private_evidence({
        "unique_characteristic": "Blue reflective ribbon tied around the top carry handle",
        "internal_feature": "Contains a Casio fx-991EX scientific calculator and green sticky notes",
        "visible_marking": "Scratched metallic zipper pull on main laptop sleeve",
    })
    db.add(PrivateItemEvidence(found_report_id=found_bp_b.id, encrypted_payload=enc_b, evidence_summary_hash=hash_b, created_by=finder.id))

    # Additional diverse demo found items (including Tamil text example)
    found_phone = FoundReport(
        reporter_user_id=finder.id,
        campus_id=campus.id,
        zone_id=zones["CANTEEN"].id,
        category="mobile_phones",
        item_name="Samsung Galaxy Blue Smartphone",
        public_description="Navy blue Android smartphone with transparent back cover found near canteen billing counter.",
        colour="Navy Blue",
        brand="Samsung",
        approx_found_at=now - timedelta(hours=14),
        custody_status="reported",
        desk_location="Student Affairs Desk",
        is_demo=True,
    )
    db.add(found_phone)
    db.flush()
    enc_ph, hash_ph = encrypt_private_evidence({
        "unique_characteristic": "Cracked tempered glass at top-left corner; mountain wallpaper on lock screen",
        "internal_feature": "Metro transit card tucked behind clear silicone case",
    })
    db.add(PrivateItemEvidence(found_report_id=found_phone.id, encrypted_payload=enc_ph, evidence_summary_hash=hash_ph, created_by=finder.id))

    found_wallet = FoundReport(
        reporter_user_id=finder.id,
        campus_id=campus.id,
        zone_id=zones["AUD"].id,
        category="wallets",
        item_name="Brown Leather Bi-Fold Wallet",
        public_description="Brown leather wallet recovered from auditorium row C after afternoon symposium.",
        colour="Brown",
        brand="Woodland",
        approx_found_at=now - timedelta(days=1, hours=2),
        custody_status="in_custodian_possession",
        desk_location="Main Security Desk",
        is_demo=True,
    )
    db.add(found_wallet)
    db.flush()
    enc_w, hash_w = encrypt_private_evidence({
        "unique_characteristic": "Embossed initials 'S.K.' inside coin flap",
        "internal_feature": "Contains library barcode slip and two Rs.50 notes",
    })
    db.add(PrivateItemEvidence(found_report_id=found_wallet.id, encrypted_payload=enc_w, evidence_summary_hash=hash_w, created_by=finder.id))

    # Tamil + English demo item
    found_keys = FoundReport(
        reporter_user_id=finder.id,
        campus_id=campus.id,
        zone_id=zones["GATE"].id,
        category="keys",
        item_name="Two-Wheeler Key Bunch (இருசக்கர வாகன சாவி)",
        public_description="Honda bike key with metallic ring found near main security gate parking.",
        colour="Silver",
        brand="Honda",
        approx_found_at=now - timedelta(hours=3),
        custody_status="in_custodian_possession",
        desk_location="Main Gate Security Office",
        is_demo=True,
    )
    db.add(found_keys)
    db.flush()

    # Student Arjun's Lost Report matching Wildcraft Backpack A
    lost_bp = LostReport(
        user_id=student.id,
        campus_id=campus.id,
        zone_id=zones["LIB"].id,
        category="bags",
        item_name="Black Wildcraft Laptop Backpack",
        public_description="Lost my matte black 28L Wildcraft laptop backpack with side mesh pockets near the Central Library reading hall.",
        colour="Black",
        brand="Wildcraft",
        approx_lost_at=now - timedelta(hours=7),
        contact_preference="in_app",
        consent_given=True,
        status="matched",
        is_demo=True,
    )
    db.add(lost_bp)
    db.flush()
    key_lost = save_private_object(bp_proc_lost.sanitized_bytes, bp_proc_lost.extension, prefix="lost")
    db.add(ItemImage(
        lost_report_id=lost_bp.id, storage_key=key_lost, mime_type=bp_proc_lost.mime_type,
        file_size_bytes=len(bp_proc_lost.sanitized_bytes), width=bp_proc_lost.width, height=bp_proc_lost.height,
        phash=bp_proc_lost.phash, dhash=bp_proc_lost.dhash, histogram_json=bp_proc_lost.histogram,
        sha256_digest=bp_proc_lost.sha256_digest, is_private=False, uploaded_by=student.id,
    ))

    # Rival claimant lost report (to show competing claimant flow)
    lost_rival = LostReport(
        user_id=rival.id,
        campus_id=campus.id,
        zone_id=zones["BLK-A"].id,
        category="bags",
        item_name="Black Laptop Bag",
        public_description="Lost a black laptop bag somewhere around the academic block.",
        colour="Black",
        brand="Wildcraft",
        approx_lost_at=now - timedelta(hours=10),
        contact_preference="in_app",
        consent_given=True,
        status="matched",
        is_demo=True,
    )
    db.add(lost_rival)
    db.flush()

    recompute_matches_for_lost_report(db, lost_bp.id)
    recompute_matches_for_lost_report(db, lost_rival.id)
    recompute_matches_for_found_report(db, found_phone.id)
    recompute_matches_for_found_report(db, found_wallet.id)
    recompute_matches_for_found_report(db, found_keys.id)

    db.commit()
    return {
        "status": "seeded",
        "campus": campus.name,
        "demo_accounts": [
            {"role": "student", "email": "arjun.demo@eec.edu.in"},
            {"role": "finder", "email": "priya.demo@eec.edu.in"},
            {"role": "rival_claimant", "email": "vikram.demo@eec.edu.in"},
            {"role": "custodian", "email": "custodian.demo@eec.edu.in"},
            {"role": "transit_custodian", "email": "rail.custodian@findback.org"},
            {"role": "admin", "email": "admin.demo@eec.edu.in"},
        ],
    }
