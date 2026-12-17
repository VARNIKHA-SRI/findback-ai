# FindBack AI — Privacy-Preserving Intelligent Lost & Found System

**Find what you lost. Prove what you own. Protect what is private.**

- **Hackathon:** Adaptics 2026 – Round 2 (Domain: Open Innovation)
- **Developer:** Sathiya Narayanan V S
- **Institution:** Easwari Engineering College, Department of Information Technology (Individual Participation)
- **License:** MIT

---

## Problem Statement

Campus and public lost-and-found workflows typically suffer from two extremes:
1. **Unstructured manual logs** where students walk between security desks without searchable discovery.
2. **Public photo/detail boards** that accidentally leak distinguishing item traits (stickers, lockscreens, pouch contents, serial suffixes), enabling fraudulent claims by anyone who views the listing.

## Solution Overview

**FindBack AI** introduces a strict **two-stage recovery mechanism**:
- **Stage 1 — Intelligent Item Discovery:** Multi-signal matching across public-safe attributes using scikit-learn TF-IDF cosine similarity (English + Tamil Unicode), RapidFuzz fuzzy name/brand matching, category compatibility, colour normalization, campus zone adjacency/Haversine distance, temporal decay with uncertainty tolerance, and real OpenCV + ImageHash visual similarity.
- **Stage 2 — Privacy-Preserving Ownership Verification:** Concealed distinguishing traits stay sealed in an encrypted **Blind Proof Vault** (Fernet authenticated encryption). A high AI match score **never** automatically proves ownership or authorizes item release—human campus custodians review decrypted evidence, deterministic fraud risk indicators, and approve a single claim to issue a single-use, expiring QR pickup pass.

## Core Innovations

1. **Dual-Stage Recovery:** Separates candidate discovery from human-reviewed private proof verification.
2. **Blind Proof Vault:** Encrypts distinguishing item characteristics at rest and isolates them from public APIs, search results, and claimant UI.
3. **Explainable AI Match Lens:** Visualizes exact signal scores, configured vs. effective redistributed weights, missing signals, and model version (`findback-ml-v1.0`).
4. **Claim Risk Guard:** Deterministic, weighted, zero-demographic fraud risk rules (`low`, `medium`, `high`, `manual_review_required`).
5. **One-Time Secure Return:** Single-use, expiring, non-PII QR & manual (`FB-XXXX-XXXX`) pickup tokens stored only as HMAC-SHA256 digests with a SHA-256 hash-chained handover audit log.

## Technology Stack

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Framer Motion, Three.js / React Three Fiber (lazy-loaded with WebGL fallback), TanStack Query, React Hook Form + Zod, Recharts, Lucide Icons.
- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, Argon2id (`argon2-cffi`), Cryptography (Fernet), PostgreSQL (`psycopg` v3; SQLite supported for local dev/test).
- **AI & Computer Vision:** scikit-learn (TF-IDF + cosine similarity), NumPy, RapidFuzz, OpenCV (`opencv-python-headless`), Pillow, ImageHash (pHash + dHash), HSV colour histograms.
- **Infrastructure & CI:** Docker, Docker Compose, Vercel SPA + API rewrite config, GitHub Actions CI.

## Quick Local Setup

### 1. Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe ..\scripts\seed_demo.py
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 2. Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. In development mode (`DEMO_MODE_ENABLED=true`), the Sign In page provides one-click synthetic demo account selection.

### 3. Docker Compose (PostgreSQL + Backend + Frontend)
```bash
cp .env.example .env
# Edit .env with strong random secrets before production use
docker compose up --build
```

## Automated Tests & Benchmarks

- **Backend tests (`pytest`):** `cd backend && .\.venv\Scripts\python.exe -m pytest -v` → **10/10 passed**
- **Frontend tests (`vitest`):** `cd frontend && npm run test` → **3/3 passed**
- **Synthetic 60-pair benchmark:** `python scripts/run_benchmark.py` → **100.0% Top-1 accuracy, 100.0% Top-3 recall, MRR 1.0** on multimodal matching (see [docs/BENCHMARK_REPORT.md](docs/BENCHMARK_REPORT.md)).

## Documentation Index

- [Architecture & Data Flow](docs/ARCHITECTURE.md)
- [AI Matching & Vision Engine](docs/AI_MATCHING.md)
- [Privacy & Security Model](docs/SECURITY.md)
- [Database Schema & ER Diagram](docs/DATABASE.md)
- [REST API v1 Reference](docs/API.md)
- [Test Report](docs/TEST_REPORT.md)
- [Benchmark Report](docs/BENCHMARK_REPORT.md)
- [Deployment Guide](docs/DEPLOYMENT.md)
- [Demo & Jury Guide](docs/DEMO_GUIDE.md)
- [Hackathon Submission Pack](docs/HACKATHON_SUBMISSION.md)
- [Known Limitations & Roadmap](docs/KNOWN_LIMITATIONS.md)
