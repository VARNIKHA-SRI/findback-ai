from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.audit_models import ApplicationSetting
from app.models.auth_models import Campus, LocationZone, Role


DEFAULT_ROLES = [
    ("user", "Standard campus member who can report lost/found items and claim owned items."),
    ("custodian", "Authorized lost-and-found desk officer who reviews claims and performs handovers."),
    ("admin", "System administrator managing campuses, zones, roles, and security audits."),
]


def ensure_base_seed(db: Session) -> Campus:
    """
    Idempotently seeds required roles, default campus/zones, and application settings.
    Does NOT create demo users or demo items in production unless demo seed is invoked.
    """
    for role_name, desc in DEFAULT_ROLES:
        existing = db.scalar(select(Role).where(Role.name == role_name))
        if not existing:
            db.add(Role(name=role_name, description=desc))
    db.flush()

    campus = db.scalar(select(Campus).where(Campus.code == "EEC-MAIN"))
    if not campus:
        campus = Campus(
            code="EEC-MAIN",
            name="Easwari Engineering College - Ramapuram Campus",
            venue_type="college_campus",
            city="Chennai",
            address_summary="Bharathi Salai, Ramapuram, Chennai",
        )
        db.add(campus)
        db.flush()

        zones = [
            ("LIB", "Central Library & Reading Hall", "library", ["BLK-A", "CANTEEN"], 13.0321, 80.1795, "Library Help Desk"),
            ("BLK-A", "IT & CSE Academic Block", "academic_block", ["LIB", "BLK-B", "AUD"], 13.0325, 80.1801, "Main Security Desk"),
            ("BLK-B", "ECE & Mechanical Block", "academic_block", ["BLK-A", "LABS"], 13.0329, 80.1806, "Main Security Desk"),
            ("CANTEEN", "Student Food Court & Atrium", "dining", ["LIB", "AUD", "GATE"], 13.0317, 80.1792, "Student Affairs Desk"),
            ("AUD", "Main Auditorium & Seminar Complex", "auditorium", ["BLK-A", "CANTEEN"], 13.0322, 80.1798, "Main Security Desk"),
            ("LABS", "Innovation & Computing Labs", "laboratory", ["BLK-B", "GATE"], 13.0332, 80.1810, "IT Lab Reception"),
            ("GATE", "Main Entrance & Security Gate", "gate", ["CANTEEN", "LABS"], 13.0312, 80.1788, "Main Gate Security Office"),
        ]
        for code, name, ztype, adj, lat, lng, desk in zones:
            db.add(
                LocationZone(
                    campus_id=campus.id,
                    code=code,
                    name=name,
                    zone_type=ztype,
                    adjacent_zone_codes=adj,
                    approx_lat=lat,
                    approx_lng=lng,
                    custody_desk_name=desk,
                )
            )

    # Second campus to verify cross-campus access isolation & multi-venue architecture
    campus_rail = db.scalar(select(Campus).where(Campus.code == "CHN-CENTRAL"))
    if not campus_rail:
        campus_rail = Campus(
            code="CHN-CENTRAL",
            name="Chennai Central Transit Hub (Demo Multi-Venue)",
            venue_type="railway_station",
            city="Chennai",
            address_summary="Park Town, Chennai",
        )
        db.add(campus_rail)
        db.flush()
        for code, name, ztype, adj, lat, lng, desk in [
            ("CONCOURSE", "Main Concourse & Ticket Hall", "transit_hall", ["PLAT-1-4"], 13.0827, 80.2755, "Station Lost Property Office"),
            ("PLAT-1-4", "Platforms 1 to 4 Waiting Area", "platform", ["CONCOURSE"], 13.0831, 80.2759, "Station Lost Property Office"),
        ]:
            db.add(
                LocationZone(
                    campus_id=campus_rail.id,
                    code=code,
                    name=name,
                    zone_type=ztype,
                    adjacent_zone_codes=adj,
                    approx_lat=lat,
                    approx_lng=lng,
                    custody_desk_name=desk,
                )
            )

    default_settings = {
        "matching_weights": {
            "text": 0.30,
            "category": 0.20,
            "image": 0.20,
            "location": 0.15,
            "time": 0.10,
            "colour": 0.05,
        },
        "ranking_bands": {"strong_candidate": 85, "potential_candidate": 65},
        "privacy_notice": (
            "Never enter Aadhaar numbers, passport numbers, full phone numbers, or secret ownership identifiers "
            "into public report descriptions."
        ),
    }
    for k, v in default_settings.items():
        if not db.get(ApplicationSetting, k):
            db.add(ApplicationSetting(key=k, value_json=v, description=f"Default {k} configuration"))

    db.commit()
    return campus
