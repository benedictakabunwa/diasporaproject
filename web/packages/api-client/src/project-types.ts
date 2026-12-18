/**
 * Typed Phase 3 DTOs for Countries, Project Categories, Project Requests, Projects,
 * Verified Professional Directory, Proposals & Itemised Quotations, Budgets, and Contracts.
 */

export interface CountryConfigDto {
  iso_code: string;
  name: string;
  default_currency: string;
  supported_currencies: string[];
  states: { code: string; name: string }[];
}

export interface ProjectCategoryItemDto {
  id: string;
  slug: string;
  name: string;
  description: string;
  mvp_stage: string;
  is_active: boolean;
  requirements_schema: Record<string, unknown>;
}

export interface CreateProjectRequestInput {
  category_slug: string;
  country_iso: string;
  state_code: string;
  city_or_locality: string;
  address_or_plot_hint?: string;
  title: string;
  scope_summary: string;
  specific_requirements?: Record<string, unknown>;
  estimated_budget_amount: string;
  currency_code: string;
  desired_timeline_months?: number;
}

export interface ProjectRequestItemDto {
  id: string;
  investor_user_id: string;
  category_slug: string;
  category_name: string;
  country_iso: string;
  state_code: string;
  city_or_locality: string;
  title: string;
  scope_summary: string;
  estimated_budget_amount: string;
  currency_code: string;
  desired_timeline_months: number | null;
  status: string;
  review_notes: string | null;
  converted_project_id?: string | null;
  created_at: string;
}

export interface ProjectSummaryItemDto {
  project_id: string;
  project_code: string;
  investor_user_id: string;
  category_slug: string;
  category_name: string;
  country_iso: string;
  currency_code: string;
  title: string;
  description: string;
  status: string;
  baseline_budget_amount: string | null;
  committed_budget_amount: string | null;
  location: {
    country_iso: string;
    state_code: string;
    city_or_locality: string;
    address_or_plot_hint: string | null;
  } | null;
  created_at: string;
}

export interface ProjectWorkspaceDto extends ProjectSummaryItemDto {
  members: {
    member_id: string;
    user_id: string;
    assigned_role: string;
    assignment_status: string;
    scope_of_responsibility: string;
    is_read_only: boolean;
    can_approve_payments: boolean;
    accepted_at: string | null;
  }[];
  transitions: {
    from_status: string | null;
    to_status: string;
    notes_or_evidence: string;
    created_at: string;
  }[];
}

export interface SubmitProposalPayload {
  proposed_role:
    | "project_manager"
    | "contractor"
    | "property_lawyer"
    | "land_surveyor"
    | "architect"
    | "engineer"
    | "quantity_surveyor"
    | "independent_inspector";
  executive_summary: string;
  approach_and_deliverables: string;
  estimated_duration_days: number;
  currency_code: string;
  tax_amount?: string;
  validity_days?: number;
  line_items: {
    description: string;
    unit: string;
    quantity: string;
    unit_price: string;
  }[];
}

export interface ProjectProposalItemDto {
  proposal_id: string;
  project_id: string;
  professional_profile_id: string;
  submitted_by_user_id: string;
  proposed_role: string;
  executive_summary: string;
  approach_and_deliverables: string;
  estimated_duration_days: number;
  total_quoted_amount: string;
  currency_code: string;
  status: string;
  investor_decision_notes: string | null;
  created_at: string;
  quotation: {
    quotation_id: string;
    reference_number: string;
    subtotal_amount: string;
    tax_amount: string;
    total_amount: string;
    currency_code: string;
    validity_days: number;
    line_items: {
      description: string;
      unit: string;
      quantity: string;
      unit_price: string;
      line_total: string;
    }[];
  } | null;
}

export interface ProjectBudgetDto {
  budget_id: string;
  project_id: string;
  currency_code: string;
  baseline_ceiling_amount: string;
  total_allocated_amount: string;
  total_committed_amount: string;
  total_disbursed_amount: string;
  remaining_uncommitted_ceiling: string;
  status: string;
  approved_at: string | null;
  items: {
    item_id: string;
    cost_category: string;
    description: string;
    allocated_amount: string;
    committed_amount: string;
    disbursed_amount: string;
    currency_code: string;
  }[];
}

export interface ContractItemDto {
  contract_id: string;
  project_id: string;
  professional_user_id: string;
  contract_number: string;
  title: string;
  contract_value: string;
  currency_code: string;
  current_version_number: int_type;
  status: string;
  professional_accepted_at: string | null;
  investor_approved_at: string | null;
  versions: {
    version_number: number;
    scope_and_deliverables: string;
    payment_terms_summary: string;
    document_vault_reference: string | null;
    professional_signed_at: string | null;
    investor_signed_at: string | null;
    created_at: string;
  }[];
}

type int_type = number;
