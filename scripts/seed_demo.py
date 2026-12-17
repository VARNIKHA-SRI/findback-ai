import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core.database import Base, SessionLocal, engine
from app.services.demo_seed import seed_demo_environment


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        result = seed_demo_environment(db)
        print("Demo seed result:", result)
    finally:
        db.close()


if __name__ == "__main__":
    main()
