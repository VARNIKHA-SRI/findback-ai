import io
import os
from pathlib import Path
import tempfile
from PIL import Image, ImageDraw
import pytest
from fastapi.testclient import TestClient

# Configure isolated test environment BEFORE importing app modules
_TEST_DIR = Path(tempfile.mkdtemp(prefix="findback_pytest_"))
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = f"sqlite:///{(_TEST_DIR / 'test.db').as_posix()}"
os.environ["STORAGE_LOCAL_DIR"] = str(_TEST_DIR / "storage")
os.environ["DEMO_MODE_ENABLED"] = "true"
os.environ["COOKIE_SECURE"] = "false"

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.main import create_app  # noqa: E402
from app.security.rate_limit import rate_limiter  # noqa: E402
from app.services.seed_service import ensure_base_seed  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_base_seed(db)
    finally:
        db.close()
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(autouse=True)
def clear_rate_limiter():
    rate_limiter.reset()


@pytest.fixture()
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client():
    app = create_app()
    with TestClient(app) as c:
        yield c


def make_test_png(color: tuple[int, int, int] = (20, 25, 35), accent: tuple[int, int, int] = (40, 180, 220)) -> bytes:
    img = Image.new("RGB", (200, 200), (240, 240, 245))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([40, 40, 160, 170], radius=16, fill=color, outline=accent, width=4)
    draw.ellipse([80, 80, 120, 120], fill=accent)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def register_and_login(client: TestClient, email: str, full_name: str, password: str = "StrongPass!123") -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": full_name, "password": password, "contact_preference": "in_app"},
    )
    assert res.status_code == 201, res.text
    return res.json()


def login_user(client: TestClient, email: str, password: str = "StrongPass!123") -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()


def csrf_headers(client: TestClient) -> dict[str, str]:
    csrf = client.cookies.get("findback_csrf", "")
    return {"X-CSRF-Token": csrf}
