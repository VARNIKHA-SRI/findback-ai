# System Architecture

## High-Level System Architecture

```mermaid
flowchart LR
    UI["React + TypeScript + R3F 3D Frontend"] --> API["FastAPI REST API (/api/v1)"]
    API --> AUTH["Argon2id Auth, HttpOnly Cookie, CSRF & RBAC"]
    AUTH --> REP["Lost & Found Report Management"]
    REP --> ML["AI Matching & OpenCV/ImageHash Vision Engine"]
    REP --> VAULT["Blind Proof Vault (Fernet Encrypted Evidence)"]
    ML --> VERIFY["Stage 2 Private Ownership Verification"]
    VAULT --> VERIFY
    VERIFY --> FRAUD["Claim Risk Guard (Deterministic Rules)"]
    FRAUD --> CUST["Authorized Campus Custodian Review"]
    CUST --> HAND["One-Time Secure Return (QR / Short Code + Hash Chain)"]
    REP --> DB[("PostgreSQL / SQLAlchemy + Alembic")]
    AUTH --> DB
    ML --> DB
    VAULT --> DB
    VERIFY --> DB
    CUST --> DB
    HAND --> DB
    REP --> OBJ[("Private Object Storage (EXIF-Stripped Files)")]
    VERIFY --> OBJ
```

## Blind Proof Vault Data-Flow Isolation

```mermaid
flowchart TD
    F["Finder Submits Found Report"] --> PUB["Public-Safe Fields (Category, Colour, Brand, Zone, Sanitized Photo)"]
    F --> PRIV["Concealed Distinguishing Traits (Stickers, Serial Suffix, Contents)"]
    PUB --> MATCH["Stage 1 AI Matching Engine (TF-IDF + ImageHash + Geo/Time)"]
    PRIV --> ENC["Fernet Authenticated Encryption (EVIDENCE_ENCRYPTION_KEY)"]
    ENC --> DBPRIV[("private_item_evidence Table")]
    MATCH --> CLAIMANT["Claimant Sees Candidate Match & Generic Non-Leaking Prompts"]
    CLAIMANT --> SUBMIT["Claimant Submits Private Answers + Optional Private Proof Image"]
    SUBMIT --> VAULT_CMP["Custodian-Only Internal Comparison Helper"]
    DBPRIV --> VAULT_CMP
    VAULT_CMP --> CUSTODIAN["Campus-Scoped Custodian Dashboard (Decrypts Evidence & Reviews Fraud Risk)"]
    CUSTODIAN -->|"Never exposed to claimants, search APIs, or public bundles"| X["Zero Public Evidence Leakage"]
```

## Monorepo Layout

- `frontend/` — React + Vite + Tailwind + Three.js liquid-glass SPA
- `backend/` — FastAPI modular backend (`api/`, `models/`, `schemas/`, `matching/`, `vision/`, `verification/`, `fraud/`, `security/`, `services/`, `alembic/`, `tests/`)
- `e2e/` — Playwright desktop & mobile E2E suite
- `datasets/synthetic/` — 60-pair synthetic matching benchmark & results
- `scripts/` — Demo seeding & benchmark evaluation runners
- `docs/` — Architecture, AI, Security, Database, API, Benchmark, Deployment, and Submission docs
