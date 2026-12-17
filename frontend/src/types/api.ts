export interface UserPublic {
  id: string;
  email: string;
  full_name: string;
  contact_preference: 'in_app' | 'email_only';
  phone_hint: string | null;
  is_active: boolean;
  is_demo: boolean;
  roles: string[];
  custodian_campus_ids: string[];
  csrf_token: string | null;
  created_at: string;
}

export interface ZoneItem {
  id: string;
  campus_id: string;
  code: string;
  name: string;
  zone_type: string;
  adjacent_zone_codes: string[];
  approx_lat: number | null;
  approx_lng: number | null;
  custody_desk_name: string;
  is_active: boolean;
}

export interface CampusItem {
  id: string;
  code: string;
  name: string;
  venue_type: string;
  city: string;
  address_summary: string;
  is_active: boolean;
  zones: ZoneItem[];
}

export interface LostReport {
  id: string;
  user_id: string;
  campus_id: string;
  zone_id: string;
  campus_name: string | null;
  zone_name: string | null;
  category: string;
  item_name: string;
  public_description: string;
  colour: string;
  brand: string | null;
  approx_lost_at: string;
  contact_preference: string;
  status: string;
  is_demo: boolean;
  image_url: string | null;
  has_private_details: boolean;
  created_at: string;
  updated_at: string;
}

export interface FoundReport {
  id: string;
  reporter_user_id: string;
  campus_id: string;
  zone_id: string;
  campus_name: string | null;
  zone_name: string | null;
  category: string;
  item_name: string;
  public_description: string;
  colour: string;
  brand: string | null;
  approx_found_at: string;
  custody_status: string;
  desk_location: string;
  is_demo: boolean;
  image_url: string | null;
  created_at: string;
  updated_at: string;
}

export interface MatchComponent {
  component_name: string;
  raw_score: number | null;
  weight_configured: number;
  weight_effective: number;
  weighted_contribution: number;
  is_available: boolean;
  details_json: Record<string, unknown>;
}

export interface MatchItem {
  id: string;
  lost_report_id: string;
  found_report_id: string;
  overall_score: number;
  band: 'strong_candidate' | 'potential_candidate' | 'low_relevance' | string;
  available_signals: string[];
  missing_signals: string[];
  explanation_text: string;
  model_version: string;
  is_stale: boolean;
  computed_at: string;
  found_summary: FoundReport | null;
  lost_summary: LostReport | null;
  components: MatchComponent[];
}

export interface OwnershipClaim {
  id: string;
  match_id: string | null;
  lost_report_id: string | null;
  found_report_id: string;
  claimant_user_id: string;
  status: string;
  decision_reason: string | null;
  additional_info_prompt: string | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
  found_summary: FoundReport | null;
  risk_level: string | null;
}

export interface FraudAssessment {
  id: string;
  claim_id: string;
  risk_score: number;
  risk_level: string;
  triggered_rules_json: Array<{
    rule_code: string;
    weight: number;
    description: string;
    detail: string;
  }>;
  explanation: string;
  assessed_at: string;
}

export interface CustodianClaimDetail {
  claim: OwnershipClaim;
  claimant_name: string;
  claimant_email: string;
  found_item: FoundReport;
  hidden_found_evidence: Record<string, string>;
  verification_attempts: Array<{
    attempt_number: number;
    answers: Record<string, string>;
    comparison_score_internal: number | null;
    comparison_notes_internal: string | null;
    evidence_image_urls: string[];
    created_at: string;
  }>;
  fraud_assessment: FraudAssessment | null;
}

export interface HandoverTokenPass {
  claim_id: string;
  found_report_id: string;
  custody_location: string;
  expires_at: string;
  short_code: string | null;
  qr_payload: string | null;
  qr_image_data_url: string | null;
  is_used: boolean;
}

export interface NotificationItem {
  id: string;
  event_type: string;
  title: string;
  message: string;
  link_url: string | null;
  is_read: boolean;
  created_at: string;
}

export interface AnalyticsOverview {
  scope: string;
  includes_demo_records: boolean;
  summary: {
    active_lost_reports: number;
    total_lost_reports: number;
    total_found_reports: number;
    pending_claims: number;
    approved_claims: number;
    recovered_items: number;
    recovery_rate_percent: number;
    recovery_rate_denominator: number;
    avg_recovery_hours: number | null;
    median_recovery_hours: number | null;
    median_custodian_review_hours: number | null;
    flagged_claims: number;
    demo_lost_count: number;
    production_lost_count: number;
  };
  category_breakdown: Array<{ category: string; lost: number; found: number }>;
  match_score_distribution: Array<{ band: string; count: number }>;
  date_trends: Array<{ date: string; found: number; returned: number }>;
}
