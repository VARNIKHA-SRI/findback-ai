from datetime import datetime
import uuid
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Auth & Users ---
class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=128)
    contact_preference: str = Field(default="in_app", pattern="^(in_app|email_only)$")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    contact_preference: str | None = Field(default=None, pattern="^(in_app|email_only)$")
    phone_hint: str | None = Field(default=None, max_length=32)


class UserPublic(ORMModel):
    id: uuid.UUID
    email: str
    full_name: str
    contact_preference: str
    phone_hint: str | None
    is_active: bool
    is_demo: bool
    roles: list[str] = []
    custodian_campus_ids: list[uuid.UUID] = []
    csrf_token: str | None = None
    created_at: datetime


# --- Campuses & Zones ---
class ZoneCreateRequest(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=160)
    zone_type: str = Field(default="academic_block", max_length=64)
    adjacent_zone_codes: list[str] = []
    approx_lat: float | None = None
    approx_lng: float | None = None
    custody_desk_name: str = Field(default="Main Security Desk", max_length=160)


class ZoneResponse(ORMModel):
    id: uuid.UUID
    campus_id: uuid.UUID
    code: str
    name: str
    zone_type: str
    adjacent_zone_codes: list[str]
    approx_lat: float | None
    approx_lng: float | None
    custody_desk_name: str
    is_active: bool


class CampusCreateRequest(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=160)
    venue_type: str = Field(default="college_campus", max_length=50)
    city: str = Field(min_length=2, max_length=100)
    address_summary: str = Field(default="", max_length=255)


class CampusResponse(ORMModel):
    id: uuid.UUID
    code: str
    name: str
    venue_type: str
    city: str
    address_summary: str
    is_active: bool
    zones: list[ZoneResponse] = []


# --- Reports ---
class LostReportCreate(BaseModel):
    campus_id: uuid.UUID
    zone_id: uuid.UUID
    category: str = Field(min_length=2, max_length=64)
    item_name: str = Field(min_length=2, max_length=160)
    public_description: str = Field(min_length=10, max_length=2000)
    colour: str = Field(min_length=2, max_length=64)
    brand: str | None = Field(default=None, max_length=100)
    approx_lost_at: datetime
    approx_lat: float | None = None
    approx_lng: float | None = None
    contact_preference: str = Field(default="in_app", pattern="^(in_app|email_only)$")
    consent_given: bool
    private_identifying_details: str | None = Field(default=None, max_length=1500)


class LostReportUpdate(BaseModel):
    zone_id: uuid.UUID | None = None
    category: str | None = Field(default=None, min_length=2, max_length=64)
    item_name: str | None = Field(default=None, min_length=2, max_length=160)
    public_description: str | None = Field(default=None, min_length=10, max_length=2000)
    colour: str | None = Field(default=None, min_length=2, max_length=64)
    brand: str | None = Field(default=None, max_length=100)
    approx_lost_at: datetime | None = None
    status: str | None = Field(default=None, pattern="^(active|recovered|withdrawn)$")
    private_identifying_details: str | None = Field(default=None, max_length=1500)


class LostReportResponse(ORMModel):
    id: uuid.UUID
    user_id: uuid.UUID
    campus_id: uuid.UUID
    zone_id: uuid.UUID
    campus_name: str | None = None
    zone_name: str | None = None
    category: str
    item_name: str
    public_description: str
    colour: str
    brand: str | None
    approx_lost_at: datetime
    contact_preference: str
    status: str
    is_demo: bool
    image_url: str | None = None
    has_private_details: bool = False
    created_at: datetime
    updated_at: datetime


class FoundReportCreate(BaseModel):
    campus_id: uuid.UUID
    zone_id: uuid.UUID
    category: str = Field(min_length=2, max_length=64)
    item_name: str = Field(min_length=2, max_length=160)
    public_description: str = Field(min_length=10, max_length=2000)
    colour: str = Field(min_length=2, max_length=64)
    brand: str | None = Field(default=None, max_length=100)
    approx_found_at: datetime
    approx_lat: float | None = None
    approx_lng: float | None = None
    desk_location: str = Field(default="Main Security Desk", max_length=160)
    private_distinguishing_details: dict[str, str] = Field(default_factory=dict)


class FoundReportUpdate(BaseModel):
    zone_id: uuid.UUID | None = None
    category: str | None = Field(default=None, min_length=2, max_length=64)
    item_name: str | None = Field(default=None, min_length=2, max_length=160)
    public_description: str | None = Field(default=None, min_length=10, max_length=2000)
    colour: str | None = Field(default=None, min_length=2, max_length=64)
    brand: str | None = Field(default=None, max_length=100)
    desk_location: str | None = Field(default=None, max_length=160)


class FoundReportPublicResponse(ORMModel):
    id: uuid.UUID
    reporter_user_id: uuid.UUID
    campus_id: uuid.UUID
    zone_id: uuid.UUID
    campus_name: str | None = None
    zone_name: str | None = None
    category: str
    item_name: str
    public_description: str
    colour: str
    brand: str | None
    approx_found_at: datetime
    custody_status: str
    desk_location: str
    is_demo: bool
    image_url: str | None = None
    created_at: datetime
    updated_at: datetime


# --- Matches ---
class MatchComponentResponse(ORMModel):
    component_name: str
    raw_score: float | None
    weight_configured: float
    weight_effective: float
    weighted_contribution: float
    is_available: bool
    details_json: dict


class MatchResponse(ORMModel):
    id: uuid.UUID
    lost_report_id: uuid.UUID
    found_report_id: uuid.UUID
    overall_score: float
    band: str
    available_signals: list[str]
    missing_signals: list[str]
    explanation_text: str
    model_version: str
    is_stale: bool
    computed_at: datetime
    found_summary: FoundReportPublicResponse | None = None
    lost_summary: LostReportResponse | None = None
    components: list[MatchComponentResponse] = []


# --- Claims & Verification ---
class ClaimSubmitRequest(BaseModel):
    found_report_id: uuid.UUID
    lost_report_id: uuid.UUID | None = None
    match_id: uuid.UUID | None = None
    answers: dict[str, str] = Field(min_length=1)


class ClaimAdditionalEvidenceRequest(BaseModel):
    answers: dict[str, str] = Field(min_length=1)


class ClaimDecisionRequest(BaseModel):
    decision: str = Field(pattern="^(approved|rejected|additional_evidence_requested)$")
    reason: str = Field(min_length=5, max_length=1000)
    additional_info_prompt: str | None = Field(default=None, max_length=500)


class ClaimResponse(ORMModel):
    id: uuid.UUID
    match_id: uuid.UUID | None
    lost_report_id: uuid.UUID | None
    found_report_id: uuid.UUID
    claimant_user_id: uuid.UUID
    status: str
    decision_reason: str | None
    additional_info_prompt: str | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    found_summary: FoundReportPublicResponse | None = None
    risk_level: str | None = None


class FraudAssessmentResponse(ORMModel):
    id: uuid.UUID
    claim_id: uuid.UUID
    risk_score: int
    risk_level: str
    triggered_rules_json: list[dict]
    explanation: str
    assessed_at: datetime


class CustodianClaimDetailResponse(BaseModel):
    claim: ClaimResponse
    claimant_name: str
    claimant_email: str
    found_item: FoundReportPublicResponse
    hidden_found_evidence: dict[str, str]
    verification_attempts: list[dict]
    fraud_assessment: FraudAssessmentResponse | None


# --- Handover ---
class HandoverVerifyRequest(BaseModel):
    code_or_token: str = Field(min_length=6, max_length=256)
    notes: str | None = Field(default=None, max_length=500)


class HandoverTokenResponse(BaseModel):
    claim_id: uuid.UUID
    found_report_id: uuid.UUID
    custody_location: str
    expires_at: datetime
    short_code: str | None = None
    qr_payload: str | None = None
    qr_image_data_url: str | None = None
    is_used: bool = False


# --- Admin & Notifications ---
class AssignCustodianRequest(BaseModel):
    user_id: uuid.UUID
    campus_id: uuid.UUID
    badge_number: str = Field(min_length=2, max_length=64)
    desk_name: str = Field(default="Central Lost & Found Office", max_length=120)


class RoleAssignRequest(BaseModel):
    role_name: str = Field(pattern="^(user|custodian|admin)$")


class NotificationResponse(ORMModel):
    id: uuid.UUID
    event_type: str
    title: str
    message: str
    link_url: str | None
    is_read: bool
    created_at: datetime
