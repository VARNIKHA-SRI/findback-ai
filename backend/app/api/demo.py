from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.database import get_db
from app.services.demo_seed import DEMO_PASSWORD, seed_demo_environment


router = APIRouter(tags=["demo"])


@router.get("/demo/info")
def demo_info():
    settings = get_settings()
    enabled = settings.DEMO_MODE_ENABLED and settings.APP_ENV.lower() != "production"
    if not enabled:
        return {"demo_enabled": False}
    return {
        "demo_enabled": True,
        "environment": settings.APP_ENV,
        "notice": "Synthetic demonstration mode only. All demo records are flagged is_demo=true.",
        "demo_accounts": [
            {"role": "Student (Owner)", "email": "arjun.demo@eec.edu.in"},
            {"role": "Finder", "email": "priya.demo@eec.edu.in"},
            {"role": "Rival Claimant", "email": "vikram.demo@eec.edu.in"},
            {"role": "EEC Custodian", "email": "custodian.demo@eec.edu.in"},
            {"role": "Admin", "email": "admin.demo@eec.edu.in"},
        ],
        "demo_password_hint": DEMO_PASSWORD,
    }


@router.post("/demo/seed")
def trigger_demo_seed(db: Session = Depends(get_db)):
    settings = get_settings()
    if not settings.DEMO_MODE_ENABLED or settings.APP_ENV.lower() == "production":
        raise HTTPException(status_code=403, detail="Demo seeding is disabled in this environment.")
    return seed_demo_environment(db)
