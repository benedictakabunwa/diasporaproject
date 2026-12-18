/**
 * Typed Phase 4 DTOs for Private Document Vault, MVP 1 Property Due Diligence,
 * MVP 2 Construction BOQs, Progress Updates, Milestones, and Independent Inspections.
 */

export interface DocumentItemDto {
  document_id: string;
  project_id: string | null;
  owner_user_id: string;
  category: string;
  title: string;
  access_scope: string;
  current_version_number: number;
  verification_status: string;
  retention_policy_tag: string;
  created_at: string;
  versions: {
    version_number: number;
    original_filename: string;
    mime_type: string;
    size_bytes: number;
    sha256_checksum: string;
    malware_scan_status: string;
    malware_scan_provider: string;
    is_sandbox_scan: boolean;
    created_at: string;
  }[];
}

export interface ExpiringDownloadLinkDto {
  document_id: string;
  version_number: number;
  expiring_download_url: string;
  expires_at: string;
  expires_in_seconds: number;
}

export interface PropertyVerificationItemDto {
  verification_id: string;
  property_id: string;
  verification_type: string;
  assigned_specialist_user_id: string;
  assigned_specialist_role: string;
  evidence_stage: string;
  finding_outcome: string;
  risk_classification: string;
  registry_or_charting_reference: string | null;
  findings_summary: string | null;
  legal_or_technical_opinion: string | null;
  evidence_document_ids: string[];
  completed_at: string | null;
  confirmed_at: string | null;
  confirmation_notes: string | null;
}

export interface PropertyItemDto {
  property_id: string;
  project_id: string;
  property_code: string;
  title: string;
  country_iso: string;
  state_code: string;
  city_or_locality: string;
  address_or_plot_description: string;
  land_area_sqm: string | null;
  claimed_title_type: string;
  seller_or_vendor_name: string | null;
  asking_price_amount: string;
  currency_code: string;
  overall_risk_classification: string;
  acquisition_status: string;
  investor_decision_notes: string | null;
  documents: {
    id: string;
    document_id: string;
    document_role: string;
    evidence_stage: string;
    notes: string;
  }[];
  verifications: PropertyVerificationItemDto[];
}

export interface BoqItemDto {
  boq_id: string;
  project_id: string;
  reference_number: string;
  title: string;
  version_number: number;
  currency_code: string;
  sections_and_items: {
    section_name: string;
    section_subtotal: string;
    items: {
      item_code: string;
      description: string;
      material_specification: string;
      unit: string;
      quantity: string;
      unit_rate: string;
      amount: string;
    }[];
  }[];
  subtotal_amount: string;
  contingency_amount: string;
  tax_amount: string;
  total_amount: string;
  status: string;
  approved_at: string | null;
}

export interface MilestoneItemDto {
  milestone_id: string;
  project_id: string;
  sequence_number: number;
  title: string;
  description: string;
  scheduled_due_date: string | null;
  allocated_amount: string;
  currency_code: string;
  requires_independent_inspection: boolean;
  status: string;
  last_submitted_by_user_id: string | null;
  inspection_approved_at: string | null;
  investor_approved_at: string | null;
  investor_approval_notes: string | null;
  submissions: {
    submission_number: number;
    submitted_by_user_id: string;
    completion_notes: string;
    evidence_document_ids: string[];
    created_at: string;
  }[];
}

export interface ProgressUpdateItemDto {
  update_id: string;
  project_id: string;
  milestone_id: string | null;
  author_user_id: string;
  headline: string;
  progress_percentage: number;
  narrative_report: string;
  media_document_ids: string[];
  created_at: string;
}

export interface InspectionItemDto {
  inspection_id: string;
  project_id: string;
  milestone_id: string | null;
  parent_inspection_id: string | null;
  inspection_round: number;
  inspector_user_id: string;
  scheduled_for: string;
  conducted_at: string | null;
  recorded_location_text: string;
  gps_consented: boolean;
  gps_latitude: string | null;
  gps_longitude: string | null;
  overall_outcome: string;
  executive_summary: string | null;
  recommendations: string | null;
  media_and_report_document_ids: string[];
  findings: {
    finding_id: string;
    item_category: string;
    severity: string;
    defect_description: string;
    corrective_action_required: string | null;
    is_resolved: boolean;
    evidence_document_ids: string[];
  }[];
}
