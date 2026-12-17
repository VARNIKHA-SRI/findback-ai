# Automated Test Report

## Summary of Executed Checks

| Suite | Command | Outcome | Scope |
| --- | --- | --- | --- |
| Backend Pytest | `backend\.venv\Scripts\python.exe -m pytest -v` | **10 / 10 PASSED** | Auth, session expiry, CSRF, RBAC, cross-campus isolation, SQLi/XSS safety, malicious upload rejection, English/Tamil text similarity, missing-image weight redistribution, stale match recomputation, private evidence isolation, conflicting claims, token reuse/expiry/unauthorized handover rejection |
| Backend Lint | `backend\.venv\Scripts\ruff.exe check backend\app backend\tests` | **PASSED (0 errors)** | Static code quality & unused import checks |
| Frontend Vitest | `npm.cmd --prefix frontend run test` | **3 / 3 PASSED** | Branding SVG, GlassUI states (skeleton/empty/error/badge), Login Zod validation |
| Frontend Typecheck & Build | `npm.cmd --prefix frontend run build` | **PASSED** | `tsc -b` + Vite production bundle with lazy-loaded 3D chunk |
| Database Migration | `alembic upgrade head` | **PASSED** | Clean schema creation across all 24 tables & partial unique constraints |

## Security Test Findings

- Zero unauthorized releases occurred across scripted claim conflict, token replay, expired token, and unprivileged handover attempts.
- Hidden distinguishing evidence in `private_item_evidence` was verified absent from `/api/v1/found-reports` and claimant `/api/v1/claims` payloads.
- Cross-campus custodian requests (`CHN-CENTRAL` custodian requesting `EEC-MAIN` item) returned `403 Forbidden` and logged a `cross_campus_unauthorized_access` security event.
- State-changing requests without `X-CSRF-Token` returned `403 Forbidden`.
- Non-image binary payloads masquerading as `image/png` were rejected with `422 Unprocessable Entity`.

## Playwright E2E Suite

- Authored in [e2e/tests/findback.spec.ts](file:///c:/Users/Administrator/Desktop/find-back/e2e/tests/findback.spec.ts) covering desktop & mobile viewports, keyboard navigation, demo seeding, AI Match Lens inspection, Stage 2 claim submission, unauthorized custodian redirect, and custodian claim approval.
- Note: Playwright Chromium browsers were not pre-installed in this offline-sandboxed workstation; run `cd e2e && npm install && npx playwright install chromium && npm run test:e2e` in a browser-enabled environment.
