# Hackathon Submission Pack — Adaptics 2026 Round 2

- **Project Name:** FindBack AI – Privacy-Preserving Intelligent Lost & Found System
- **Tagline:** Find what you lost. Prove what you own. Protect what is private.
- **Developer:** Sathiya Narayanan V S — Easwari Engineering College, Department of Information Technology (Individual)

## Abstract

Campus and public lost-and-found systems face an inherent tension between discoverability and security: exposing rich descriptions or photos helps owners locate missing items, yet simultaneously leaks distinguishing traits to dishonest claimants. **FindBack AI** resolves this dilemma through a dual-stage architecture. Stage 1 performs explainable multi-signal item discovery using scikit-learn TF-IDF cosine similarity, RapidFuzz fuzzy matching, perceptual image hashing, HSV colour histograms, campus zone graphs, and temporal tolerance. Stage 2 protects ownership integrity via an encrypted **Blind Proof Vault**, where concealed traits remain inaccessible to claimants and search indexes. Deterministic behavioral rules (**Claim Risk Guard**) flag suspicious claim patterns for human custodian review, and approved claims culminate in a single-use, expiring, non-PII QR/short-code handover recorded in a SHA-256 hash-chained audit trail.

## 3-Minute Jury Demonstration Script

- **0:00–0:30 (Problem & Architecture):** Introduce the two-backpack problem: two identical black backpacks on campus cannot be safely returned through public photo boards alone. Show the interactive 3D hero & dual-stage architecture.
- **0:30–1:15 (Stage 1 — Explainable AI Match Lens):** Log in as demo student Arjun. Open Potential Matches and the Recharts Match Lens breakdown showing exact text, pHash/HSV image, zone, and time contributions.
- **1:15–2:00 (Stage 2 — Blind Proof Vault & Claim Risk Guard):** Submit Arjun's real private proof, show a rival claimant submitting a wrong guess, then switch to Custodian Desk to inspect decrypted ground truth side-by-side with deterministic fraud flags.
- **2:00–2:45 (One-Time Secure Return):** Approve Arjun's claim, display the non-PII QR & `FB-XXXX-XXXX` pass, verify handover at the custodian desk, and demonstrate immediate `409 Conflict` rejection on token replay.
- **2:45–3:00 (Analytics & Benchmarks):** Show real DB analytics and 100% Top-3 recall on the 60-pair synthetic benchmark.

## LinkedIn Project Showcase Draft

> Excited to present **FindBack AI** for Adaptics 2026 (Round 2)!
>
> Most lost-and-found platforms either hide everything behind manual registers or leak private item clues on public boards. With FindBack AI, **a high AI match score never authorizes item release**:
> - **Explainable AI Match Lens:** TF-IDF + RapidFuzz + ImageHash (pHash/dHash) + OpenCV HSV histograms + campus zone graphs.
> - **Blind Proof Vault:** Fernet-encrypted distinguishing evidence isolated from public APIs and claimants.
> - **Claim Risk Guard:** Explainable, deterministic anti-fraud rules without demographic bias.
> - **One-Time Secure Return:** Single-use expiring QR & `FB-XXXX-XXXX` codes backed by HMAC digests and a SHA-256 hash-chained audit log.
>
> Built with React, TypeScript, Three.js, FastAPI, SQLAlchemy, Alembic, and PostgreSQL.

## Anticipated Jury Q&A

1. **Why not let CLIP or an LLM auto-approve claims?**
   *Answer:* High similarity cannot prove legal ownership. Keeping a human custodian in the loop with encrypted evidence prevents prompt injection, visual spoofing, and false releases.
2. **How do you prevent two custodians from approving two different claims for the same item simultaneously?**
   *Answer:* PostgreSQL/SQLite partial unique index `uq_one_active_approved_claim_per_found_item` (`WHERE status IN ('approved', 'handed_over')`) combined with transactional validation rejects conflicting approvals with HTTP 409.
3. **Can FindBack AI expand beyond college campuses?**
   *Answer:* Yes. `campuses` includes `venue_type` (`college_campus`, `railway_station`, `airport`, `shopping_mall`, `library`), and a second transit hub (`CHN-CENTRAL`) is already seeded to verify cross-venue custodian isolation.
