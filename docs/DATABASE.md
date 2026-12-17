# Database Architecture & ER Diagram

All 24+ tables are defined in SQLAlchemy 2.0 (`backend/app/models/`) and managed via Alembic (`backend/alembic/`).

## Key Integrity Guarantees

- **Unique active match pairs:** `uq_match_lost_found_pair` on `(lost_report_id, found_report_id)`.
- **Single approved/handed-over claim per found item:** Partial unique index `uq_one_active_approved_claim_per_found_item` (`WHERE status IN ('approved', 'handed_over')`) on `ownership_claims(found_report_id)`.
- **Transactional atomic handover:** Verifying a `HandoverToken` updates `handover_tokens.used_at`, `ownership_claims.status`, `found_reports.custody_status`, `lost_reports.status`, and `handover_events` in one database transaction.

## Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o{ user_roles : has
    roles ||--o{ user_roles : grants
    users ||--o{ sessions : owns
    users ||--o{ custodian_assignments : assigned
    campuses ||--o{ custodian_assignments : scopes
    campuses ||--o{ location_zones : contains
    users ||--o{ lost_reports : files
    users ||--o{ found_reports : reports
    campuses ||--o{ lost_reports : locates
    campuses ||--o{ found_reports : locates
    location_zones ||--o{ lost_reports : approx_zone
    location_zones ||--o{ found_reports : approx_zone
    lost_reports ||--o{ item_images : attaches
    found_reports ||--o{ item_images : attaches
    lost_reports ||--o| private_item_evidence : seals
    found_reports ||--o| private_item_evidence : seals
    lost_reports ||--o{ matches : evaluates
    found_reports ||--o{ matches : evaluates
    matches ||--o{ match_components : explains
    found_reports ||--o{ ownership_claims : claimed_by
    users ||--o{ ownership_claims : submits
    ownership_claims ||--o{ verification_attempts : logs
    ownership_claims ||--o{ claim_evidence : attaches
    ownership_claims ||--o| fraud_assessments : scores
    found_reports ||--o{ custody_records : tracks
    ownership_claims ||--o{ handover_tokens : issues
    handover_tokens ||--o{ handover_events : chains
    users ||--o{ notifications : receives
    users ||--o{ audit_logs : performs
    users ||--o{ security_events : triggers
```
