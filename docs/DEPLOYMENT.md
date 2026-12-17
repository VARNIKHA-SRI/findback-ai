# Deployment Guide

## 1. Prerequisites & Secrets

Generate cryptographically strong secrets before deploying:
```bash
python -c "import secrets; print('SESSION_SECRET=' + secrets.token_urlsafe(48))"
python -c "import secrets; print('FILE_SIGNING_SECRET=' + secrets.token_urlsafe(48))"
python -c "from cryptography.fernet import Fernet; print('EVIDENCE_ENCRYPTION_KEY=' + Fernet.generate_key().decode())"
```
Set `APP_ENV=production`, `COOKIE_SECURE=true`, `DEMO_MODE_ENABLED=false` (unless hosting a public sandbox), and exact `ALLOWED_ORIGINS`.

## 2. Docker Compose (Recommended Self-Hosted / VM)

```bash
cp .env.example .env
# Populate PostgreSQL password and generated keys in .env
docker compose up --build -d
```

## 3. Split Production Hosting (Vercel Frontend + Render/Railway Backend + Hosted PostgreSQL)

1. **Database:** Provision a managed PostgreSQL 16 database (e.g., Neon or Render PostgreSQL) and copy `DATABASE_URL` (`postgresql+psycopg://...`).
2. **Backend (Render / Railway):**
   - Root directory: `backend`
   - Build command: `pip install -r requirements.txt`
   - Start command: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Health check path: `/api/v1/health`
   - Mount a persistent disk at `/app/storage/private` (or configure S3-compatible private bucket env vars).
3. **Frontend (Vercel):**
   - Root directory: `frontend`
   - Update `frontend/vercel.json` rewrite destination to your backend URL so `/api/*` proxies same-origin (simplifying HttpOnly session cookies).
   - Build command: `npm run build`, Output directory: `dist`.

> **Current Status:** Deployment configurations (`Dockerfile`, `docker-compose.yml`, `vercel.json`, GitHub Actions CI) are prepared and validated locally; live cloud deployment requires developer hosting credentials and has not been pushed to a public host yet.
