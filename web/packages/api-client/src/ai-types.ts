/**
 * Phase 7 DTOs: Advisory AI Assistant (Section 15).
 * Every response carries explicit `is_stub`, `advisory_only`, `requires_human_review`,
 * and `guardrail_disclaimer` fields.
 */

export interface AiGuardrailEnvelope {
  provider_name: string;
  is_stub: boolean;
  advisory_only: boolean;
  requires_human_review: boolean;
  guardrail_disclaimer: string;
}

export interface AiProgressSummaryDto extends AiGuardrailEnvelope {
  project_id: string;
  delay_risk_level: "on_track" | "watch" | "elevated_delay_risk" | string;
  summary_text: string;
  risk_indicators: string[];
  recommended_next_steps: string[];
}

export interface AiCostAnalysisDto extends AiGuardrailEnvelope {
  project_id: string;
  currency_code: string;
  baseline_budget_amount: string | null;
  quoted_total_amount: string | null;
  variance_percentage: string | null;
  anomalies: string[];
  advisory_notes: string;
}

export interface AiDocumentExtractionDto extends AiGuardrailEnvelope {
  project_id: string;
  document_id: string;
  document_category: string;
  extracted_fields: Record<string, unknown>;
  missing_or_unverified_warnings: string[];
}

export interface AiRequestClassificationDto extends AiGuardrailEnvelope {
  suggested_category_slug: string;
  suggested_specialists: string[];
  confidence_label: string;
  rationale: string;
}

export interface AiProposalExplainDto extends AiGuardrailEnvelope {
  project_id: string;
  proposal_id: string;
  plain_language_summary: string;
  key_considerations: string[];
}
