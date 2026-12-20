/**
 * Typed REST client for Diaspora Project Hub (`/api/v1`).
 * Enforces X-Request-ID tracing, Idempotency-Key requirements on financial mutations,
 * and standard DPH error envelope parsing.
 */

export interface DphApiErrorPayload {
  error: {
    code: string;
    message: string;
    request_id: string;
    details: Record<string, unknown>;
  };
}

export class DphApiClientError extends Error {
  public readonly statusCode: number;
  public readonly code: string;
  public readonly requestId: string;
  public readonly details: Record<string, unknown>;

  constructor(statusCode: number, payload: DphApiErrorPayload["error"]) {
    super(payload.message);
    this.name = "DphApiClientError";
    this.statusCode = statusCode;
    this.code = payload.code;
    this.requestId = payload.request_id;
    this.details = payload.details;
  }
}

export interface SystemInfoDto {
  platform: string;
  abbreviation: string;
  tagline: string;
  version: string;
  environment: string;
  initial_operating_country: string;
  default_currency: string;
  payment_provider_mode: string;
  live_payments_enabled: boolean;
  supported_roles_count: number;
}

export interface DphClientOptions {
  baseUrl?: string;
  getAccessToken?: () => string | null;
  fetchImpl?: typeof fetch;
}

export class DphApiClient {
  private readonly baseUrl: string;
  private readonly getAccessToken?: () => string | null;
  private readonly fetchImpl: typeof fetch;

  constructor(options: DphClientOptions = {}) {
    this.baseUrl = (options.baseUrl ?? "http://localhost:8000/api/v1").replace(/\/$/, "");
    this.getAccessToken = options.getAccessToken;
    this.fetchImpl = options.fetchImpl ?? fetch;
  }

  public async request<T>(
    path: string,
    init: RequestInit & { idempotencyKey?: string; requiresIdempotency?: boolean } = {}
  ): Promise<T> {
    if (init.requiresIdempotency && !init.idempotencyKey) {
      throw new Error(
        `Financial mutation "${path}" requires an explicit UUIDv4 idempotencyKey.`
      );
    }

    const headers = new Headers(init.headers);
    headers.set("Accept", "application/json");
    if (init.body && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    if (!headers.has("X-Request-ID")) {
      headers.set("X-Request-ID", `req_web_${crypto.randomUUID().replace(/-/g, "").slice(0, 16)}`);
    }
    if (init.idempotencyKey) {
      headers.set("Idempotency-Key", init.idempotencyKey);
    }
    const token = this.getAccessToken?.();
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }

    const response = await this.fetchImpl(`${this.baseUrl}${path}`, {
      ...init,
      headers,
    });

    if (!response.ok) {
      let parsed: DphApiErrorPayload | null = null;
      try {
        parsed = (await response.json()) as DphApiErrorPayload;
      } catch {
        parsed = null;
      }
      throw new DphApiClientError(
        response.status,
        parsed?.error ?? {
          code: `HTTP_${response.status}`,
          message: response.statusText || "Unexpected API error",
          request_id: response.headers.get("X-Request-ID") ?? "req_unknown",
          details: {},
        }
      );
    }

    return (await response.json()) as T;
  }

  public getSystemInfo(): Promise<SystemInfoDto> {
    return this.request<SystemInfoDto>("/system/info", { method: "GET" });
  }
}

import type {
  AdminVerificationQueueItemDto,
  MfaSetupDto,
  ProfessionalOnboardingPayload,
  ProfessionalProfileDto,
  RegisterPayload,
  RegisterResultDto,
  SubmitKycPayload,
  TokenBundleDto,
  UserMeDto,
  VerificationDecisionStatus,
  VerificationRequestSummaryDto,
} from "./auth-types";

export interface DphPhase2AuthApi {
  register(payload: RegisterPayload): Promise<RegisterResultDto>;
  login(email: string, password: string): Promise<TokenBundleDto>;
  verifyMfaChallenge(challengeToken: string, totpCode: string): Promise<TokenBundleDto>;
  setupMfa(): Promise<MfaSetupDto>;
  activateMfa(totpCode: string): Promise<{ mfa_enabled: boolean }>;
  confirmEmailOtp(code: string): Promise<{ is_email_verified: boolean }>;
  confirmPhoneOtp(code: string): Promise<{ is_phone_verified: boolean }>;
  getMe(): Promise<UserMeDto>;
  submitKyc(payload: SubmitKycPayload): Promise<VerificationRequestSummaryDto>;
  getVerificationHistory(): Promise<VerificationRequestSummaryDto[]>;
  submitProfessionalOnboarding(
    payload: ProfessionalOnboardingPayload
  ): Promise<ProfessionalProfileDto>;
  listVerificationQueue(statusFilter?: string): Promise<AdminVerificationQueueItemDto[]>;
  decideVerification(
    requestId: string,
    decisionStatus: VerificationDecisionStatus,
    reviewNotes: string
  ): Promise<AdminVerificationQueueItemDto>;
}

export function createPhase2AuthApi(client: DphApiClient): DphPhase2AuthApi {
  return {
    register: (payload) =>
      client.request<RegisterResultDto>("/auth/register", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    login: (email, password) =>
      client.request<TokenBundleDto>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      }),
    verifyMfaChallenge: (challengeToken, totpCode) =>
      client.request<TokenBundleDto>("/auth/mfa/verify", {
        method: "POST",
        body: JSON.stringify({ mfa_challenge_token: challengeToken, totp_code: totpCode }),
      }),
    setupMfa: () => client.request<MfaSetupDto>("/auth/mfa/setup", { method: "POST" }),
    activateMfa: (totpCode) =>
      client.request<{ mfa_enabled: boolean }>("/auth/mfa/activate", {
        method: "POST",
        body: JSON.stringify({ totp_code: totpCode }),
      }),
    confirmEmailOtp: (code) =>
      client.request<{ is_email_verified: boolean }>("/auth/verify-email/confirm", {
        method: "POST",
        body: JSON.stringify({ code }),
      }),
    confirmPhoneOtp: (code) =>
      client.request<{ is_phone_verified: boolean }>("/auth/verify-phone/confirm", {
        method: "POST",
        body: JSON.stringify({ code }),
      }),
    getMe: () => client.request<UserMeDto>("/users/me", { method: "GET" }),
    submitKyc: (payload) =>
      client.request<VerificationRequestSummaryDto>("/users/me/kyc", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    getVerificationHistory: () =>
      client.request<VerificationRequestSummaryDto[]>("/users/me/verification-history", {
        method: "GET",
      }),
    submitProfessionalOnboarding: (payload) =>
      client.request<ProfessionalProfileDto>("/professionals/onboarding", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    listVerificationQueue: (statusFilter) => {
      const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
      return client.request<AdminVerificationQueueItemDto[]>(`/admin/verifications${qs}`, {
        method: "GET",
      });
    },
    decideVerification: (requestId, decisionStatus, reviewNotes) =>
      client.request<AdminVerificationQueueItemDto>(
        `/admin/verifications/${encodeURIComponent(requestId)}/decision`,
        {
          method: "POST",
          body: JSON.stringify({
            decision_status: decisionStatus,
            review_notes: reviewNotes,
          }),
        }
      ),
  };
}

import type {
  ContractItemDto,
  CountryConfigDto,
  CreateProjectRequestInput,
  ProjectBudgetDto,
  ProjectCategoryItemDto,
  ProjectProposalItemDto,
  ProjectRequestItemDto,
  ProjectSummaryItemDto,
  ProjectWorkspaceDto,
  SubmitProposalPayload,
} from "./project-types";

export interface DphPhase3ProjectsApi {
  listCountries(): Promise<CountryConfigDto[]>;
  listCategories(includeInactive?: boolean): Promise<ProjectCategoryItemDto[]>;
  browseVerifiedMarketplace(params?: {
    countryIso?: string;
    category?: string;
    stateCode?: string;
  }): Promise<ProfessionalProfileDto[]>;
  getVerifiedProfessionalDetail(profileId: string): Promise<ProfessionalProfileDto>;
  createProjectRequest(payload: CreateProjectRequestInput): Promise<ProjectRequestItemDto>;
  listProjectRequests(): Promise<ProjectRequestItemDto[]>;
  reviewProjectRequest(
    requestId: string,
    decision: "approve_and_open_project" | "reject",
    reviewNotes: string
  ): Promise<ProjectRequestItemDto>;
  listMyProjects(): Promise<ProjectSummaryItemDto[]>;
  listRfpOpportunities(): Promise<ProjectSummaryItemDto[]>;
  getProjectWorkspace(projectId: string): Promise<ProjectWorkspaceDto>;
  submitProposal(
    projectId: string,
    payload: SubmitProposalPayload
  ): Promise<ProjectProposalItemDto>;
  listProjectProposals(projectId: string): Promise<ProjectProposalItemDto[]>;
  decideProposal(
    projectId: string,
    proposalId: string,
    decision: "accepted" | "rejected",
    decisionNotes: string
  ): Promise<ProjectProposalItemDto>;
  getProjectBudget(projectId: string): Promise<ProjectBudgetDto>;
  approveProjectBudget(projectId: string): Promise<ProjectBudgetDto>;
  listProjectContracts(projectId: string): Promise<ContractItemDto[]>;
  professionalAcceptContract(contractId: string): Promise<ContractItemDto>;
  investorApproveContract(contractId: string): Promise<ContractItemDto>;
}

export function createPhase3ProjectsApi(client: DphApiClient): DphPhase3ProjectsApi {
  return {
    listCountries: () => client.request<CountryConfigDto[]>("/countries", { method: "GET" }),
    listCategories: (includeInactive = false) =>
      client.request<ProjectCategoryItemDto[]>(
        `/categories${includeInactive ? "?include_inactive=true" : ""}`,
        { method: "GET" }
      ),
    browseVerifiedMarketplace: (params = {}) => {
      const search = new URLSearchParams();
      if (params.countryIso) search.set("country_iso", params.countryIso);
      if (params.category) search.set("category", params.category);
      if (params.stateCode) search.set("state_code", params.stateCode);
      const qs = search.toString() ? `?${search.toString()}` : "";
      return client.request<ProfessionalProfileDto[]>(`/professionals/directory${qs}`, {
        method: "GET",
      });
    },
    getVerifiedProfessionalDetail: (profileId) =>
      client.request<ProfessionalProfileDto>(
        `/professionals/directory/${encodeURIComponent(profileId)}`,
        { method: "GET" }
      ),
    createProjectRequest: (payload) =>
      client.request<ProjectRequestItemDto>("/projects/requests", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    listProjectRequests: () =>
      client.request<ProjectRequestItemDto[]>("/projects/requests", { method: "GET" }),
    reviewProjectRequest: (requestId, decision, reviewNotes) =>
      client.request<ProjectRequestItemDto>(
        `/admin/project-requests/${encodeURIComponent(requestId)}/review`,
        {
          method: "POST",
          body: JSON.stringify({ decision, review_notes: reviewNotes }),
        }
      ),
    listMyProjects: () =>
      client.request<ProjectSummaryItemDto[]>("/projects", { method: "GET" }),
    listRfpOpportunities: () =>
      client.request<ProjectSummaryItemDto[]>("/projects/opportunities", { method: "GET" }),
    getProjectWorkspace: (projectId) =>
      client.request<ProjectWorkspaceDto>(`/projects/${encodeURIComponent(projectId)}`, {
        method: "GET",
      }),
    submitProposal: (projectId, payload) =>
      client.request<ProjectProposalItemDto>(
        `/projects/${encodeURIComponent(projectId)}/proposals`,
        {
          method: "POST",
          body: JSON.stringify(payload),
        }
      ),
    listProjectProposals: (projectId) =>
      client.request<ProjectProposalItemDto[]>(
        `/projects/${encodeURIComponent(projectId)}/proposals`,
        { method: "GET" }
      ),
    decideProposal: (projectId, proposalId, decision, decisionNotes) =>
      client.request<ProjectProposalItemDto>(
        `/projects/${encodeURIComponent(projectId)}/proposals/${encodeURIComponent(proposalId)}/decision`,
        {
          method: "POST",
          body: JSON.stringify({ decision, decision_notes: decisionNotes }),
        }
      ),
    getProjectBudget: (projectId) =>
      client.request<ProjectBudgetDto>(`/projects/${encodeURIComponent(projectId)}/budget`, {
        method: "GET",
      }),
    approveProjectBudget: (projectId) =>
      client.request<ProjectBudgetDto>(
        `/projects/${encodeURIComponent(projectId)}/budget/approve`,
        { method: "POST" }
      ),
    listProjectContracts: (projectId) =>
      client.request<ContractItemDto[]>(`/projects/${encodeURIComponent(projectId)}/contracts`, {
        method: "GET",
      }),
    professionalAcceptContract: (contractId) =>
      client.request<ContractItemDto>(
        `/contracts/${encodeURIComponent(contractId)}/professional-accept`,
        { method: "POST" }
      ),
    investorApproveContract: (contractId) =>
      client.request<ContractItemDto>(
        `/contracts/${encodeURIComponent(contractId)}/investor-approve`,
        { method: "POST" }
      ),
  };
}

import type {
  BoqItemDto,
  DocumentItemDto,
  ExpiringDownloadLinkDto,
  InspectionItemDto,
  MilestoneItemDto,
  ProgressUpdateItemDto,
  PropertyItemDto,
  PropertyVerificationItemDto,
} from "./execution-types";

export interface DphPhase4ExecutionApi {
  listProjectDocuments(projectId: string, category?: string): Promise<DocumentItemDto[]>;
  getExpiringDownloadLink(documentId: string, versionNumber?: number): Promise<ExpiringDownloadLinkDto>;
  listProjectProperties(projectId: string): Promise<PropertyItemDto[]>;
  decidePropertyAcquisition(
    propertyId: string,
    decision: "investor_approved" | "investor_rejected",
    decisionNotes: string
  ): Promise<PropertyItemDto>;
  officerConfirmPropertyCheck(
    verificationId: string,
    confirmationNotes: string
  ): Promise<PropertyVerificationItemDto>;
  listProjectBoqs(projectId: string): Promise<BoqItemDto[]>;
  approveBoq(boqId: string): Promise<BoqItemDto>;
  listProjectMilestones(projectId: string): Promise<MilestoneItemDto[]>;
  submitMilestoneWork(
    milestoneId: string,
    completionNotes: string,
    evidenceDocumentIds?: string[]
  ): Promise<MilestoneItemDto>;
  investorApproveMilestone(milestoneId: string, approvalNotes: string): Promise<MilestoneItemDto>;
  listProgressUpdates(projectId: string): Promise<ProgressUpdateItemDto[]>;
  postProgressUpdate(
    projectId: string,
    payload: {
      milestone_id?: string;
      headline: string;
      progress_percentage: number;
      narrative_report: string;
      media_document_ids?: string[];
    }
  ): Promise<ProgressUpdateItemDto>;
  listProjectInspections(projectId: string): Promise<InspectionItemDto[]>;
  submitInspectionReport(
    inspectionId: string,
    payload: {
      overall_outcome: "approved" | "rejected_corrections_required" | "reinspection_required";
      executive_summary: string;
      recommendations?: string;
      gps_consented: boolean;
      gps_latitude?: string;
      gps_longitude?: string;
    }
  ): Promise<InspectionItemDto>;
}

export function createPhase4ExecutionApi(client: DphApiClient): DphPhase4ExecutionApi {
  return {
    listProjectDocuments: (projectId, category) => {
      const qs = category ? `?category=${encodeURIComponent(category)}` : "";
      return client.request<DocumentItemDto[]>(
        `/projects/${encodeURIComponent(projectId)}/documents${qs}`,
        { method: "GET" }
      );
    },
    getExpiringDownloadLink: (documentId, versionNumber) => {
      const qs = versionNumber ? `?version_number=${versionNumber}` : "";
      return client.request<ExpiringDownloadLinkDto>(
        `/documents/${encodeURIComponent(documentId)}/download-link${qs}`,
        { method: "GET" }
      );
    },
    listProjectProperties: (projectId) =>
      client.request<PropertyItemDto[]>(
        `/projects/${encodeURIComponent(projectId)}/properties`,
        { method: "GET" }
      ),
    decidePropertyAcquisition: (propertyId, decision, decisionNotes) =>
      client.request<PropertyItemDto>(
        `/properties/${encodeURIComponent(propertyId)}/investor-decision`,
        {
          method: "POST",
          body: JSON.stringify({ decision, decision_notes: decisionNotes }),
        }
      ),
    officerConfirmPropertyCheck: (verificationId, confirmationNotes) =>
      client.request<PropertyVerificationItemDto>(
        `/admin/property-verifications/${encodeURIComponent(verificationId)}/confirm`,
        {
          method: "POST",
          body: JSON.stringify({ confirmation_notes: confirmationNotes }),
        }
      ),
    listProjectBoqs: (projectId) =>
      client.request<BoqItemDto[]>(`/projects/${encodeURIComponent(projectId)}/boqs`, {
        method: "GET",
      }),
    approveBoq: (boqId) =>
      client.request<BoqItemDto>(`/boqs/${encodeURIComponent(boqId)}/approve`, {
        method: "POST",
      }),
    listProjectMilestones: (projectId) =>
      client.request<MilestoneItemDto[]>(
        `/projects/${encodeURIComponent(projectId)}/milestones`,
        { method: "GET" }
      ),
    submitMilestoneWork: (milestoneId, completionNotes, evidenceDocumentIds = []) =>
      client.request<MilestoneItemDto>(
        `/milestones/${encodeURIComponent(milestoneId)}/submit`,
        {
          method: "POST",
          body: JSON.stringify({
            completion_notes: completionNotes,
            evidence_document_ids: evidenceDocumentIds,
          }),
        }
      ),
    investorApproveMilestone: (milestoneId, approvalNotes) =>
      client.request<MilestoneItemDto>(
        `/milestones/${encodeURIComponent(milestoneId)}/approve`,
        {
          method: "POST",
          body: JSON.stringify({ approval_notes: approvalNotes }),
        }
      ),
    listProgressUpdates: (projectId) =>
      client.request<ProgressUpdateItemDto[]>(
        `/projects/${encodeURIComponent(projectId)}/progress-updates`,
        { method: "GET" }
      ),
    postProgressUpdate: (projectId, payload) =>
      client.request<ProgressUpdateItemDto>(
        `/projects/${encodeURIComponent(projectId)}/progress-updates`,
        {
          method: "POST",
          body: JSON.stringify(payload),
        }
      ),
    listProjectInspections: (projectId) =>
      client.request<InspectionItemDto[]>(
        `/projects/${encodeURIComponent(projectId)}/inspections`,
        { method: "GET" }
      ),
    submitInspectionReport: (inspectionId, payload) =>
      client.request<InspectionItemDto>(
        `/inspections/${encodeURIComponent(inspectionId)}/report`,
        {
          method: "POST",
          body: JSON.stringify(payload),
        }
      ),
  };
}

import type {
  AdminFinancialGovernanceReportDto,
  LedgerTransactionItemDto,
  PaymentInstructionItemDto,
  ProjectFinancialSummaryDto,
  ReceiptItemDto,
  ReconciliationItemDto,
} from "./finance-types";

export interface DphPhase5FinanceApi {
  getProjectFinancialSummary(projectId: string): Promise<ProjectFinancialSummaryDto>;
  listProjectLedger(projectId: string): Promise<LedgerTransactionItemDto[]>;
  recordPartnerFunding(
    projectId: string,
    idempotencyKey: string,
    payload: {
      amount: string;
      currency_code: string;
      partner_deposit_reference: string;
      original_remittance_currency?: string;
      recorded_exchange_rate?: string;
    }
  ): Promise<LedgerTransactionItemDto>;
  authorizeMilestonePayment(
    milestoneId: string,
    idempotencyKey: string,
    beneficiaryUserId: string
  ): Promise<PaymentInstructionItemDto>;
  listProjectPayments(projectId: string): Promise<PaymentInstructionItemDto[]>;
  listProjectReceipts(projectId: string): Promise<ReceiptItemDto[]>;
  submitInvoice(
    projectId: string,
    payload: {
      milestone_id?: string;
      amount: string;
      currency_code: string;
      description: string;
      vault_document_id?: string;
    }
  ): Promise<{ invoice_id: string; invoice_number: string; status: string }>;
  getAdminFinancialReport(): Promise<AdminFinancialGovernanceReportDto>;
  listReconciliations(): Promise<ReconciliationItemDto[]>;
  reconcilePaymentInstruction(payload: {
    payment_instruction_id: string;
    statement_reference: string;
    statement_amount: string;
    currency_code: string;
    notes?: string;
  }): Promise<ReconciliationItemDto>;
  reversePaymentInstruction(
    instructionId: string,
    idempotencyKey: string,
    reason: string
  ): Promise<PaymentInstructionItemDto>;
}

export function createPhase5FinanceApi(client: DphApiClient): DphPhase5FinanceApi {
  return {
    getProjectFinancialSummary: (projectId) =>
      client.request<ProjectFinancialSummaryDto>(
        `/projects/${encodeURIComponent(projectId)}/finance/summary`,
        { method: "GET" }
      ),
    listProjectLedger: (projectId) =>
      client.request<LedgerTransactionItemDto[]>(
        `/projects/${encodeURIComponent(projectId)}/finance/ledger`,
        { method: "GET" }
      ),
    recordPartnerFunding: (projectId, idempotencyKey, payload) =>
      client.request<LedgerTransactionItemDto>(
        `/projects/${encodeURIComponent(projectId)}/finance/partner-funding`,
        {
          method: "POST",
          requiresIdempotency: true,
          idempotencyKey,
          body: JSON.stringify(payload),
        }
      ),
    authorizeMilestonePayment: (milestoneId, idempotencyKey, beneficiaryUserId) =>
      client.request<PaymentInstructionItemDto>(
        `/milestones/${encodeURIComponent(milestoneId)}/payment-instructions`,
        {
          method: "POST",
          requiresIdempotency: true,
          idempotencyKey,
          body: JSON.stringify({ beneficiary_user_id: beneficiaryUserId }),
        }
      ),
    listProjectPayments: (projectId) =>
      client.request<PaymentInstructionItemDto[]>(
        `/projects/${encodeURIComponent(projectId)}/payments`,
        { method: "GET" }
      ),
    listProjectReceipts: (projectId) =>
      client.request<ReceiptItemDto[]>(
        `/projects/${encodeURIComponent(projectId)}/receipts`,
        { method: "GET" }
      ),
    submitInvoice: (projectId, payload) =>
      client.request<{ invoice_id: string; invoice_number: string; status: string }>(
        `/projects/${encodeURIComponent(projectId)}/invoices`,
        {
          method: "POST",
          body: JSON.stringify(payload),
        }
      ),
    getAdminFinancialReport: () =>
      client.request<AdminFinancialGovernanceReportDto>("/admin/finance/report", {
        method: "GET",
      }),
    listReconciliations: () =>
      client.request<ReconciliationItemDto[]>("/admin/finance/reconciliations", {
        method: "GET",
      }),
    reconcilePaymentInstruction: (payload) =>
      client.request<ReconciliationItemDto>("/admin/finance/reconciliations", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    reversePaymentInstruction: (instructionId, idempotencyKey, reason) =>
      client.request<PaymentInstructionItemDto>(
        `/payments/instructions/${encodeURIComponent(instructionId)}/reverse`,
        {
          method: "POST",
          requiresIdempotency: true,
          idempotencyKey,
          body: JSON.stringify({ reason }),
        }
      ),
  };
}

import type {
  AnnouncementItemDto,
  ConversationItemDto,
  ConversationType,
  DisputeItemDto,
  DisputeResolutionOutcome,
  MessageItemDto,
  NotificationItemDto,
  OpenDisputePayload,
  PublishAnnouncementPayload,
} from "./communication-types";

export interface DphPhase6CommunicationApi {
  listConversations(projectId: string): Promise<ConversationItemDto[]>;
  createConversation(
    projectId: string,
    title: string,
    conversationType?: ConversationType
  ): Promise<ConversationItemDto>;
  listMessages(projectId: string, conversationId?: string): Promise<MessageItemDto[]>;
  postMessage(
    projectId: string,
    payload: { body: string; conversation_id?: string; attachment_document_id?: string }
  ): Promise<MessageItemDto>;
  listNotifications(params?: { unreadOnly?: boolean; category?: string }): Promise<NotificationItemDto[]>;
  getUnreadNotificationCount(): Promise<{ unread_count: number }>;
  markNotificationRead(notificationId: string): Promise<NotificationItemDto>;
  markAllNotificationsRead(): Promise<{ unread_count: number }>;
  listAnnouncements(countryIso?: string): Promise<AnnouncementItemDto[]>;
  publishAnnouncement(payload: PublishAnnouncementPayload): Promise<AnnouncementItemDto>;
  openDispute(projectId: string, payload: OpenDisputePayload): Promise<DisputeItemDto>;
  listProjectDisputes(projectId: string): Promise<DisputeItemDto[]>;
  getDispute(disputeId: string): Promise<DisputeItemDto>;
  respondToDispute(disputeId: string, body: string): Promise<DisputeItemDto>;
  attachDisputeEvidence(
    disputeId: string,
    documentId: string,
    evidenceNote: string
  ): Promise<DisputeItemDto>;
  listAdminDisputes(params?: { status?: string; severity?: string }): Promise<DisputeItemDto[]>;
  escalateDispute(
    disputeId: string,
    escalationReason: string,
    holdProjectPayouts?: boolean
  ): Promise<DisputeItemDto>;
  resolveDispute(
    disputeId: string,
    payload: {
      resolution_outcome: DisputeResolutionOutcome;
      resolution_summary: string;
      financial_action_note?: string;
      release_payout_hold?: boolean;
    }
  ): Promise<DisputeItemDto>;
}

export function createPhase6CommunicationApi(client: DphApiClient): DphPhase6CommunicationApi {
  const p = (projectId: string) => `/projects/${encodeURIComponent(projectId)}`;
  const d = (disputeId: string) => encodeURIComponent(disputeId);
  return {
    listConversations: (projectId) =>
      client.request<ConversationItemDto[]>(`${p(projectId)}/conversations`, { method: "GET" }),
    createConversation: (projectId, title, conversationType = "project_general") =>
      client.request<ConversationItemDto>(`${p(projectId)}/conversations`, {
        method: "POST",
        body: JSON.stringify({ title, conversation_type: conversationType }),
      }),
    listMessages: (projectId, conversationId) => {
      const qs = conversationId ? `?conversation_id=${encodeURIComponent(conversationId)}` : "";
      return client.request<MessageItemDto[]>(`${p(projectId)}/messages${qs}`, { method: "GET" });
    },
    postMessage: (projectId, payload) =>
      client.request<MessageItemDto>(`${p(projectId)}/messages`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    listNotifications: (params = {}) => {
      const search = new URLSearchParams();
      if (params.unreadOnly) search.set("unread_only", "true");
      if (params.category) search.set("category", params.category);
      const qs = search.toString() ? `?${search.toString()}` : "";
      return client.request<NotificationItemDto[]>(`/notifications${qs}`, { method: "GET" });
    },
    getUnreadNotificationCount: () =>
      client.request<{ unread_count: number }>("/notifications/unread-count", { method: "GET" }),
    markNotificationRead: (notificationId) =>
      client.request<NotificationItemDto>(
        `/notifications/${encodeURIComponent(notificationId)}/read`,
        { method: "PATCH" }
      ),
    markAllNotificationsRead: () =>
      client.request<{ unread_count: number }>("/notifications/read-all", { method: "POST" }),
    listAnnouncements: (countryIso) => {
      const qs = countryIso ? `?country_iso=${encodeURIComponent(countryIso)}` : "";
      return client.request<AnnouncementItemDto[]>(`/announcements${qs}`, { method: "GET" });
    },
    publishAnnouncement: (payload) =>
      client.request<AnnouncementItemDto>("/admin/announcements", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    openDispute: (projectId, payload) =>
      client.request<DisputeItemDto>(`${p(projectId)}/disputes`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    listProjectDisputes: (projectId) =>
      client.request<DisputeItemDto[]>(`${p(projectId)}/disputes`, { method: "GET" }),
    getDispute: (disputeId) =>
      client.request<DisputeItemDto>(`/disputes/${d(disputeId)}`, { method: "GET" }),
    respondToDispute: (disputeId, body) =>
      client.request<DisputeItemDto>(`/disputes/${d(disputeId)}/responses`, {
        method: "POST",
        body: JSON.stringify({ body }),
      }),
    attachDisputeEvidence: (disputeId, documentId, evidenceNote) =>
      client.request<DisputeItemDto>(`/disputes/${d(disputeId)}/evidence`, {
        method: "POST",
        body: JSON.stringify({ document_id: documentId, evidence_note: evidenceNote }),
      }),
    listAdminDisputes: (params = {}) => {
      const search = new URLSearchParams();
      if (params.status) search.set("status", params.status);
      if (params.severity) search.set("severity", params.severity);
      const qs = search.toString() ? `?${search.toString()}` : "";
      return client.request<DisputeItemDto[]>(`/admin/disputes${qs}`, { method: "GET" });
    },
    escalateDispute: (disputeId, escalationReason, holdProjectPayouts = true) =>
      client.request<DisputeItemDto>(`/admin/disputes/${d(disputeId)}/escalate`, {
        method: "POST",
        body: JSON.stringify({
          escalation_reason: escalationReason,
          hold_project_payouts: holdProjectPayouts,
        }),
      }),
    resolveDispute: (disputeId, payload) =>
      client.request<DisputeItemDto>(`/admin/disputes/${d(disputeId)}/resolve`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
  };
}

import type {
  AiCostAnalysisDto,
  AiDocumentExtractionDto,
  AiProgressSummaryDto,
  AiProposalExplainDto,
  AiRequestClassificationDto,
} from "./ai-types";

export interface DphPhase7AiApi {
  getProjectProgressSummary(projectId: string): Promise<AiProgressSummaryDto>;
  analyzeProjectCosts(projectId: string): Promise<AiCostAnalysisDto>;
  extractDocumentFields(projectId: string, documentId: string): Promise<AiDocumentExtractionDto>;
  classifyProjectRequest(title: string, description: string): Promise<AiRequestClassificationDto>;
  explainProposal(projectId: string, proposalId: string): Promise<AiProposalExplainDto>;
}

export function createPhase7AiApi(client: DphApiClient): DphPhase7AiApi {
  const p = (projectId: string) => `/ai/projects/${encodeURIComponent(projectId)}`;
  return {
    getProjectProgressSummary: (projectId) =>
      client.request<AiProgressSummaryDto>(`${p(projectId)}/progress-summary`, { method: "POST" }),
    analyzeProjectCosts: (projectId) =>
      client.request<AiCostAnalysisDto>(`${p(projectId)}/cost-analysis`, { method: "POST" }),
    extractDocumentFields: (projectId, documentId) =>
      client.request<AiDocumentExtractionDto>(
        `${p(projectId)}/documents/${encodeURIComponent(documentId)}/extract`,
        { method: "POST" }
      ),
    classifyProjectRequest: (title, description) =>
      client.request<AiRequestClassificationDto>("/ai/requests/classify", {
        method: "POST",
        body: JSON.stringify({ title, description }),
      }),
    explainProposal: (projectId, proposalId) =>
      client.request<AiProposalExplainDto>(
        `${p(projectId)}/proposals/${encodeURIComponent(proposalId)}/explain`,
        { method: "POST" }
      ),
  };
}
