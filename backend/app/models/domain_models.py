import uuid
from datetime import datetime
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base
from app.models.auth_models import JSONVariant, utcnow


class LostReport(Base):
    __tablename__ = "lost_reports"
    __table_args__ = (
        Index("ix_lost_reports_campus_cat_status", "campus_id", "category", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    campus_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("campuses.id", ondelete="RESTRICT"), nullable=False, index=True)
    zone_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("location_zones.id", ondelete="RESTRICT"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    item_name: Mapped[str] = mapped_column(String(160), nullable=False)
    public_description: Mapped[str] = mapped_column(Text, nullable=False)
    colour: Mapped[str] = mapped_column(String(64), nullable=False)
    brand: Mapped[str | None] = mapped_column(String(100), nullable=True)
    approx_lost_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    approx_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    approx_lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    contact_preference: Mapped[str] = mapped_column(String(50), default="in_app", nullable=False)
    consent_given: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="active", nullable=False, index=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class FoundReport(Base):
    __tablename__ = "found_reports"
    __table_args__ = (
        Index("ix_found_reports_campus_cat_custody", "campus_id", "category", "custody_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    reporter_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    campus_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("campuses.id", ondelete="RESTRICT"), nullable=False, index=True)
    zone_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("location_zones.id", ondelete="RESTRICT"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    item_name: Mapped[str] = mapped_column(String(160), nullable=False)
    public_description: Mapped[str] = mapped_column(Text, nullable=False)
    colour: Mapped[str] = mapped_column(String(64), nullable=False)
    brand: Mapped[str | None] = mapped_column(String(100), nullable=True)
    approx_found_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    approx_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    approx_lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    custody_status: Mapped[str] = mapped_column(String(64), default="reported", nullable=False, index=True)
    desk_location: Mapped[str] = mapped_column(String(160), default="Main Security Desk", nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class ItemImage(Base):
    __tablename__ = "item_images"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    lost_report_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("lost_reports.id", ondelete="CASCADE"), nullable=True, index=True)
    found_report_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("found_reports.id", ondelete="CASCADE"), nullable=True, index=True)
    claim_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True, index=True)
    storage_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    phash: Mapped[str] = mapped_column(String(64), nullable=False)
    dhash: Mapped[str] = mapped_column(String(64), nullable=False)
    histogram_json: Mapped[list[float]] = mapped_column(JSONVariant, nullable=False)
    sha256_digest: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_private: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    uploaded_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PrivateItemEvidence(Base):
    __tablename__ = "private_item_evidence"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    lost_report_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("lost_reports.id", ondelete="CASCADE"), nullable=True, unique=True)
    found_report_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("found_reports.id", ondelete="CASCADE"), nullable=True, unique=True)
    encrypted_payload: Mapped[str] = mapped_column(Text, nullable=False)
    encryption_key_id: Mapped[str] = mapped_column(String(32), default="fernet-v1", nullable=False)
    evidence_summary_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class Match(Base):
    __tablename__ = "matches"
    __table_args__ = (
        UniqueConstraint("lost_report_id", "found_report_id", name="uq_match_lost_found_pair"),
        Index("ix_matches_lost_score", "lost_report_id", "overall_score"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    lost_report_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("lost_reports.id", ondelete="CASCADE"), nullable=False, index=True)
    found_report_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("found_reports.id", ondelete="CASCADE"), nullable=False, index=True)
    overall_score: Mapped[float] = mapped_column(Float, nullable=False)
    band: Mapped[str] = mapped_column(String(32), nullable=False)
    available_signals: Mapped[list[str]] = mapped_column(JSONVariant, default=list, nullable=False)
    missing_signals: Mapped[list[str]] = mapped_column(JSONVariant, default=list, nullable=False)
    explanation_text: Mapped[str] = mapped_column(Text, nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), default="findback-ml-v1.0", nullable=False)
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    components: Mapped[list["MatchComponent"]] = relationship("MatchComponent", back_populates="match", cascade="all, delete-orphan")


class MatchComponent(Base):
    __tablename__ = "match_components"
    __table_args__ = (UniqueConstraint("match_id", "component_name", name="uq_match_component_name"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    match_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True)
    component_name: Mapped[str] = mapped_column(String(32), nullable=False)
    raw_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    weight_configured: Mapped[float] = mapped_column(Float, nullable=False)
    weight_effective: Mapped[float] = mapped_column(Float, nullable=False)
    weighted_contribution: Mapped[float] = mapped_column(Float, nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False)
    details_json: Mapped[dict] = mapped_column(JSONVariant, default=dict, nullable=False)

    match: Mapped["Match"] = relationship("Match", back_populates="components")


class OwnershipClaim(Base):
    __tablename__ = "ownership_claims"
    __table_args__ = (
        Index(
            "uq_one_active_approved_claim_per_found_item",
            "found_report_id",
            unique=True,
            sqlite_where=text("status IN ('approved', 'handed_over')"),
            postgresql_where=text("status IN ('approved', 'handed_over')"),
        ),
        Index("ix_claims_found_status", "found_report_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    match_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("matches.id", ondelete="SET NULL"), nullable=True, index=True)
    lost_report_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("lost_reports.id", ondelete="SET NULL"), nullable=True, index=True)
    found_report_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("found_reports.id", ondelete="CASCADE"), nullable=False, index=True)
    claimant_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(48), default="pending_review", nullable=False, index=True)
    reviewer_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    additional_info_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class VerificationAttempt(Base):
    __tablename__ = "verification_attempts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    claim_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("ownership_claims.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    encrypted_answers: Mapped[str] = mapped_column(Text, nullable=False)
    comparison_score_internal: Mapped[float | None] = mapped_column(Float, nullable=True)
    comparison_notes_internal: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ClaimEvidence(Base):
    __tablename__ = "claim_evidence"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    claim_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("ownership_claims.id", ondelete="CASCADE"), nullable=False, index=True)
    uploader_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(48), nullable=False)
    encrypted_content: Mapped[str] = mapped_column(Text, nullable=False)
    image_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("item_images.id", ondelete="SET NULL"), nullable=True)
    sha256_digest: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class FraudAssessment(Base):
    __tablename__ = "fraud_assessments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    claim_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("ownership_claims.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    risk_score: Mapped[int] = mapped_column(Integer, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    triggered_rules_json: Mapped[list[dict]] = mapped_column(JSONVariant, default=list, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
