# REST API v1 Reference

Base URL: `/api/v1` — Live OpenAPI / Swagger UI available at `/api/v1/docs`.

## Endpoint Groups

- **Auth & Users (`/auth`, `/users`):**
  - `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`
  - `POST /auth/forgot-password`, `POST /auth/reset-password`
  - `GET /users/me`, `PATCH /users/me`, `POST /users/me/request-deletion`
- **Campuses & Zones (`/campuses`, `/zones`):**
  - `GET /campuses`, `POST /campuses` (admin), `GET /zones`, `POST /campuses/{id}/zones` (admin)
- **Reports & Signed Files (`/lost-reports`, `/found-reports`, `/files`):**
  - `POST /lost-reports`, `GET /lost-reports`, `GET /lost-reports/{id}`, `PATCH /lost-reports/{id}`, `POST /lost-reports/{id}/image`
  - `POST /found-reports`, `GET /found-reports`, `PATCH /found-reports/{id}`, `POST /found-reports/{id}/image`
  - `GET /files/{file_id}?expires=...&sig=...`
- **AI Matching (`/matches`):**
  - `GET /matches`, `GET /matches/{match_id}`, `POST /matches/recompute/{lost_report_id}`
- **Verification, Claims & Fraud (`/verification`, `/claims`, `/fraud-assessments`):**
  - `GET /verification/prompts`
  - `POST /claims`, `GET /claims/mine`, `POST /claims/{id}/additional-evidence`, `POST /claims/{id}/evidence-image`
  - `GET /fraud-assessments` (custodian/admin), `GET /fraud-assessments/{claim_id}` (custodian/admin)
- **Custodian & Handover (`/custodian`, `/handover`):**
  - `GET /custodian/inventory`, `POST /custodian/found-items/{id}/confirm-custody`
  - `GET /custodian/claims`, `GET /custodian/claims/{claim_id}`, `POST /custodian/claims/{claim_id}/decision`
  - `GET /handover/claim/{claim_id}`, `POST /handover/verify`, `GET /custodian/history`
- **Notifications, Analytics, Admin & Health:**
  - `GET /notifications`, `PATCH /notifications/{id}/read`, `POST /notifications/read-all`
  - `GET /analytics/overview`, `GET /recovery-history`
  - `GET /admin/users`, `POST /admin/users/{id}/roles`, `POST /admin/custodians`, `GET /admin/audit-logs`, `GET /admin/settings`, `PATCH /admin/settings/{key}`
  - `GET /health`, `GET /demo/info`, `POST /demo/seed`
