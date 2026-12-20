/**
 * Phase 6 DTOs: Project messaging, Notification Centre, Announcements and Disputes.
 * Mirrors backend `app/modules/{messaging,notifications,disputes}/router.py`.
 */

export type ConversationType = "project_general" | "dispute_thread" | "support_escalation";

export interface ConversationItemDto {
  conversation_id: string;
  project_id: string;
  conversation_type: ConversationType | string;
  title: string;
  created_by_user_id: string;
  is_archived: boolean;
  last_message_at: string | null;
  created_at: string;
}

export interface MessageItemDto {
  message_id: string;
  conversation_id: string;
  project_id: string;
  sender_user_id: string;
  sender_name: string;
  body: string;
  attachment_document_id: string | null;
  attachment_file_name: string | null;
  is_system_event: boolean;
  created_at: string;
}

export type NotificationCategory =
  | "message"
  | "milestone"
  | "inspection"
  | "payment"
  | "dispute"
  | "verification"
  | "announcement"
  | "project";

export interface NotificationItemDto {
  notification_id: string;
  project_id: string | null;
  category: NotificationCategory | string;
  title: string;
  body: string;
  action_url: string | null;
  channels_dispatched: string[];
  delivery_status: string;
  /** True when dispatched through a sandbox provider (no real email/SMS/push was sent). */
  is_sandbox: boolean;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export type AnnouncementSeverity = "info" | "warning" | "critical";

export interface AnnouncementItemDto {
  announcement_id: string;
  target_country_iso: string | null;
  target_role_slug: string | null;
  title: string;
  body: string;
  severity: AnnouncementSeverity | string;
  is_active: boolean;
  published_at: string;
}

export type DisputeCategory =
  | "quality_defect"
  | "delay"
  | "payment_discrepancy"
  | "property_title"
  | "professional_conduct"
  | "contract_breach"
  | "other";

export type DisputeSeverity = "low" | "medium" | "high" | "critical";

export type DisputeStatus =
  | "open"
  | "under_review"
  | "awaiting_response"
  | "escalated"
  | "resolved"
  | "closed";

export type DisputeResolutionOutcome =
  | "upheld_investor"
  | "upheld_professional"
  | "compromise_settlement"
  | "withdrawn"
  | "dismissed";

export interface DisputeResponseItemDto {
  response_id: string;
  author_user_id: string;
  author_role_context: string;
  response_type: string;
  body: string;
  created_at: string;
}

export interface DisputeEvidenceItemDto {
  evidence_id: string;
  submitted_by_user_id: string;
  document_id: string;
  evidence_note: string;
  created_at: string;
}

export interface DisputeItemDto {
  dispute_id: string;
  dispute_number: string;
  project_id: string;
  raised_by_user_id: string;
  milestone_id: string | null;
  payment_instruction_id: string | null;
  subject_professional_user_id: string | null;
  category: DisputeCategory | string;
  severity: DisputeSeverity | string;
  title: string;
  description: string;
  status: DisputeStatus | string;
  hold_project_payouts: boolean;
  escalated_at: string | null;
  escalation_reason: string | null;
  resolution_outcome: DisputeResolutionOutcome | string | null;
  resolution_summary: string | null;
  financial_action_note: string | null;
  resolved_at: string | null;
  created_at: string;
  responses: DisputeResponseItemDto[];
  evidence_items: DisputeEvidenceItemDto[];
}

export interface OpenDisputePayload {
  category: DisputeCategory;
  severity?: DisputeSeverity;
  title: string;
  description: string;
  milestone_id?: string;
  payment_instruction_id?: string;
  subject_professional_user_id?: string;
  hold_project_payouts?: boolean;
  evidence_document_ids?: string[];
}

export interface PublishAnnouncementPayload {
  title: string;
  body: string;
  target_country_iso?: string;
  target_role_slug?: string;
  severity?: AnnouncementSeverity;
  broadcast_to_users?: boolean;
}

export const DISPUTE_CATEGORY_LABELS: Record<DisputeCategory, string> = {
  quality_defect: "Quality or workmanship defect",
  delay: "Project delay",
  payment_discrepancy: "Payment discrepancy",
  property_title: "Property title concern",
  professional_conduct: "Professional conduct",
  contract_breach: "Contract breach",
  other: "Other",
};

export const DISPUTE_OUTCOME_LABELS: Record<DisputeResolutionOutcome, string> = {
  upheld_investor: "Upheld in investor's favour",
  upheld_professional: "Upheld in professional's favour",
  compromise_settlement: "Compromise settlement",
  withdrawn: "Withdrawn by complainant",
  dismissed: "Dismissed",
};
