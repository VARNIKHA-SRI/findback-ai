from functools import lru_cache
import os
import secrets
from pathlib import Path
from cryptography.fernet import Fernet
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "FindBack AI"
    APP_ENV: str = "development"
    API_PREFIX: str = "/api/v1"
    DEBUG: bool = False

    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'findback_dev.db').as_posix()}"

    SESSION_SECRET: str = ""
    EVIDENCE_ENCRYPTION_KEY: str = ""
    FILE_SIGNING_SECRET: str = ""

    ALLOWED_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"
    SESSION_TTL_HOURS: int = 24

    STORAGE_BACKEND: str = "local"
    STORAGE_LOCAL_DIR: str = str(BASE_DIR / "storage" / "private")
    STORAGE_ENDPOINT: str = ""
    STORAGE_BUCKET: str = "findback-private-evidence"
    STORAGE_ACCESS_KEY: str = ""
    STORAGE_SECRET_KEY: str = ""

    MAX_UPLOAD_BYTES: int = 5 * 1024 * 1024  # 5 MB
    MAX_IMAGE_DIMENSION: int = 4096
    MAX_IMAGE_PIXELS: int = 16_000_000  # 16 MP decompression bomb guard

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "noreply@findback.local"

    DEMO_MODE_ENABLED: bool = True

    # Configurable matching weights
    MATCH_WEIGHT_TEXT: float = 0.30
    MATCH_WEIGHT_CATEGORY: float = 0.20
    MATCH_WEIGHT_IMAGE: float = 0.20
    MATCH_WEIGHT_LOCATION: float = 0.15
    MATCH_WEIGHT_TIME: float = 0.10
    MATCH_WEIGHT_COLOUR: float = 0.05

    # Ranking bands
    BAND_STRONG_THRESHOLD: float = 85.0
    BAND_POTENTIAL_THRESHOLD: float = 65.0

    # Handover & Claim security limits
    HANDOVER_TOKEN_TTL_MINUTES: int = 60
    HANDOVER_MAX_VERIFY_ATTEMPTS: int = 5
    CLAIM_MAX_ATTEMPTS_PER_MATCH: int = 3

    @model_validator(mode="after")
    def validate_and_initialize_secrets(self) -> "Settings":
        is_prod = self.APP_ENV.lower() == "production"
        for field_name in ("SESSION_SECRET", "EVIDENCE_ENCRYPTION_KEY", "FILE_SIGNING_SECRET"):
            val = getattr(self, field_name)
            if not val or "CHANGE_ME" in val:
                if is_prod:
                    raise ValueError(f"{field_name} must be securely configured in production.")
                if field_name == "EVIDENCE_ENCRYPTION_KEY":
                    # Persist dev key locally in memory/env for process consistency
                    generated = os.environ.setdefault("FINDBACK_DEV_FERNET_KEY", Fernet.generate_key().decode())
                    setattr(self, field_name, generated)
                else:
                    env_key = f"FINDBACK_DEV_{field_name}"
                    generated = os.environ.setdefault(env_key, secrets.token_urlsafe(48))
                    setattr(self, field_name, generated)
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
