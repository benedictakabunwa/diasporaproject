/**
 * Typed Phase 2 DTOs for Authentication, User Profiles, KYC, Professional Onboarding,
 * and Admin Verification Officer workflows.
 */

export interface RegisterPayload {
  email: string;
  phone_number?: string;
  password: string;
  first_name: string;
  last_name: string;
  country_of_residence_iso: string;
  nationality_iso: string;
  account_type: "investor" | "professional";
  professional_capabilities?: string[];
}

export interface RegisterResultDto {
  user_id: string;
  email: string;
  assigned_roles: string[];
  is_email_verified: boolean;
  is_phone_verified: boolean;
  kyc_verification_status: string;
  sandbox_otp_preview?: {
    is_sandbox_preview: boolean;
    email_otp?: string | null;
    phone_otp?: string | null;
  } | null;
}

export interface TokenBundleDto {
  mfa_required: boolean;
  mfa_challenge_token?: string | null;
  access_token?: string | null;
  refresh_token?: string | null;
  token_type: string;
  expires_in_seconds?: number | null;
  roles: string[];
}

export interface MfaSetupDto {
  provisioning_uri: string;
  manual_entry_key: string;
  mfa_enabled: boolean;
}

export interface UserMeDto {
  user_id: string;
  email: string;
  phone_number: string | null;
  first_name: string;
  last_name: string;
  country_of_residence_iso: string;
  nationality_iso: string;
  preferred_language: string;
  timezone: string;
  is_email_verified: boolean;
  is_phone_verified: boolean;
  mfa_enabled: boolean;
  account_status: string;
  kyc_verification_status: string;
  roles: string[];
  project_scoped_roles: { role: string; scope_project_id: string }[];
  is_read_only_observer: boolean;
}

export interface SubmitKycPayload {
  identity_document_type: string;
  identity_document_reference: string;
  liveness_selfie_reference?: string;
}

export interface VerificationRequestSummaryDto {
  request_id: string;
  subject_type: string;
  status: string;
  provider_adapter: string;
  is_sandbox: boolean;
  review_notes: string | null;
  created_at: string;
  records: {
    from_status: string | null;
    to_status: string;
    provider_name: string;
    is_sandbox: boolean;
    notes: string;
    created_at: string;
  }[];
}

export interface ProfessionalOnboardingPayload {
  business_name?: string;
  business_registration_number?: string;
  headline: string;
  bio: string;
  years_of_experience: number;
  service_country_iso: string;
  service_states: string[];
  service_categories: string[];
  qualifications: {
    institution: string;
    qualification_title: string;
    graduation_year?: number;
    document_reference?: string;
  }[];
  licences: {
    regulatory_body: string;
    association_name?: string;
    licence_number: string;
    issued_date?: string;
    expiry_date?: string;
    document_reference?: string;
  }[];
}

export interface ProfessionalProfileDto {
  profile_id: string;
  user_id: string;
  full_name: string;
  business_name: string | null;
  business_registration_number: string | null;
  headline: string;
  bio: string;
  years_of_experience: number;
  service_country_iso: string;
  service_states: string[];
  service_categories: string[];
  verification_status: string;
  is_verified_badge_active: boolean;
  verified_at: string | null;
  verification_request_id?: string | null;
  licences: {
    id: string;
    regulatory_body: string;
    association_name: string | null;
    licence_number: string;
    expiry_date: string | null;
    verification_status: string;
  }[];
}

export interface AdminVerificationQueueItemDto {
  request_id: string;
  user_id: string;
  applicant_email: string;
  applicant_name: string;
  subject_type: string;
  subject_id: string;
  status: string;
  provider_adapter: string;
  is_sandbox: boolean;
  submitted_evidence: Record<string, unknown>;
  review_notes: string | null;
  reviewed_by_user_id: string | null;
  reviewed_at: string | null;
  created_at: string;
}

export type VerificationDecisionStatus =
  | "under_review"
  | "verified"
  | "rejected"
  | "suspended"
  | "expired";
