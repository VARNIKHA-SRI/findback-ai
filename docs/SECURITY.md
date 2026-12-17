# Privacy & Security Model

## Implemented Controls

1. **Password Hashing:** Argon2id via `argon2-cffi` (`time_cost=2, memory_cost=65536, parallelism=2`).
2. **Session & CSRF Protection:** Random 32-byte session tokens stored only as HMAC-SHA256 digests (`SESSION_SECRET`) inside HttpOnly `findback_session` cookies (`SameSite=lax`, `Secure` configurable via `COOKIE_SECURE`). State-changing methods (`POST`, `PUT`, `PATCH`, `DELETE`) enforce `X-CSRF-Token` validation against the active session's CSRF secret.
3. **Blind Proof Vault Encryption:** Distinguishing item evidence (`private_item_evidence`), claimant answers (`verification_attempts`), and `claim_evidence` payloads are encrypted with Fernet (`EVIDENCE_ENCRYPTION_KEY`) before DB persistence.
4. **Role & Campus-Scope Authorization:** Public `/auth/register` strictly assigns `user`. Custodians are provisioned by admins via `custodian_assignments` and restricted via `ensure_campus_access()` to their assigned campuses.
5. **Upload Hardening (`backend/app/vision/processor.py`):**
   - `Image.MAX_IMAGE_PIXELS = 16_000_000` decompression bomb guard.
   - `Image.verify()` + strict format allowlist (`JPEG`, `PNG`, `WEBP`) + 5 MB size cap.
   - Re-encoding via Pillow strips all EXIF/GPS metadata.
   - Randomized UUID filenames stored in private storage and served only via short-lived HMAC-signed URLs (`/api/v1/files/{id}?expires=...&sig=...`), with private claim images enforcing uploader/custodian/admin checks.
6. **Rate Limiting & Security Headers:** Sliding-window per-IP / per-user rate limiters on auth, report creation, claim submission, and handover verification; CSP, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, and correlation IDs on every response.
7. **Tamper-Evident Handover Audit:** Handover tokens store only HMAC digests (`token_digest`, `short_code_digest`), expire automatically, limit failed guesses, and record SHA-256 hash-chained `handover_events`.
8. **Zero Demographic Fraud Scoring:** `backend/app/fraud/engine.py` uses purely behavioral rules (attempt bursts, duplicate evidence SHA-256, competing claims, security warnings, token abuse).

## Documented Limitations & Assumptions

- In-memory rate limiting resets on single-process restart; multi-worker production deployments should back rate limits with Redis.
- Hash-chained `handover_events` provide tamper-evidence against silent row alteration within the database, assuming periodic external checkpointing for full non-repudiation.
- No formal third-party penetration test or legal compliance certification is claimed for this hackathon prototype.
