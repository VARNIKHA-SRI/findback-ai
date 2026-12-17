from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.api import auth, campuses, claims, custodian, demo, matches, platform, reports
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.security.middleware import SecurityHeadersMiddleware
from app.services.seed_service import ensure_base_seed


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    # Ensure schema tables exist for local SQLite dev/test; production uses Alembic migrations
    if settings.DATABASE_URL.startswith("sqlite"):
        Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_base_seed(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="FindBack AI API",
        description="Privacy-Preserving Intelligent Lost & Found System API v1",
        version="1.0.0",
        docs_url="/api/v1/docs",
        openapi_url="/api/v1/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token", "X-Correlation-ID"],
    )

    @app.exception_handler(Exception)
    async def safe_global_exception_handler(request: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content={
                "detail": "An unexpected internal error occurred.",
                "correlation_id": getattr(request.state, "correlation_id", None),
            },
        )

    prefix = settings.API_PREFIX
    app.include_router(auth.router, prefix=prefix)
    app.include_router(campuses.router, prefix=prefix)
    app.include_router(reports.router, prefix=prefix)
    app.include_router(matches.router, prefix=prefix)
    app.include_router(claims.router, prefix=prefix)
    app.include_router(custodian.router, prefix=prefix)
    app.include_router(platform.router, prefix=prefix)
    app.include_router(demo.router, prefix=prefix)
    return app


app = create_app()
