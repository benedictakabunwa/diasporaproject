import React from "react";

export type BadgeTone = "success" | "warning" | "danger" | "info" | "neutral" | "gold";

const TONE_CLASSES: Record<BadgeTone, string> = {
  success: "bg-[#E6F4EF] text-[#1F7A5C] border-[#B8E1D2]",
  warning: "bg-[#FDF3E4] text-[#C77D1A] border-[#F2D5A7]",
  danger: "bg-[#FCEAEA] text-[#B83232] border-[#F2B8B8]",
  info: "bg-[#E8F0FC] text-[#1E5AA8] border-[#BDD3F5]",
  neutral: "bg-[#F4F7FA] text-[#526277] border-[#D3DCE6]",
  gold: "bg-[#FAF3E3] text-[#8E681F] border-[#E2BC72]",
};

export function StatusBadge({
  label,
  tone = "neutral",
}: {
  label: string;
  tone?: BadgeTone;
}) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${TONE_CLASSES[tone]}`}
    >
      {label}
    </span>
  );
}

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "gold" | "outline" | "danger";
  isLoading?: boolean;
}

export function Button({
  variant = "primary",
  isLoading = false,
  className = "",
  children,
  disabled,
  ...rest
}: ButtonProps) {
  const variantStyles: Record<NonNullable<ButtonProps["variant"]>, string> = {
    primary: "bg-[#102B50] text-white hover:bg-[#183B6B] focus-visible:ring-[#102B50]",
    gold: "bg-[#D6A84F] text-[#102B50] font-semibold hover:bg-[#E2BC72] focus-visible:ring-[#D6A84F]",
    outline:
      "bg-white text-[#253447] border border-[#D3DCE6] hover:bg-[#F4F7FA] focus-visible:ring-[#102B50]",
    danger: "bg-[#B83232] text-white hover:opacity-95 focus-visible:ring-[#B83232]",
  };

  return (
    <button
      disabled={disabled || isLoading}
      className={`inline-flex items-center justify-center gap-2 rounded-[8px] px-4 py-2 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60 ${variantStyles[variant]} ${className}`}
      {...rest}
    >
      {isLoading ? "Processing..." : children}
    </button>
  );
}

export function Card({
  title,
  subtitle,
  action,
  children,
  className = "",
}: {
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section
      className={`rounded-[12px] border border-[#D3DCE6] bg-white p-6 shadow-[0_2px_8px_rgba(16,43,80,0.06)] ${className}`}
    >
      {(title || action) && (
        <header className="mb-4 flex flex-wrap items-start justify-between gap-3">
          <div>
            {title && <h2 className="text-base font-semibold text-[#253447]">{title}</h2>}
            {subtitle && <p className="mt-0.5 text-xs text-[#526277]">{subtitle}</p>}
          </div>
          {action && <div>{action}</div>}
        </header>
      )}
      {children}
    </section>
  );
}

export function KpiCard({
  label,
  value,
  caption,
  badge,
}: {
  label: string;
  value: string;
  caption: string;
  badge?: React.ReactNode;
}) {
  return (
    <div className="rounded-[12px] border border-[#D3DCE6] bg-white p-5 shadow-[0_2px_8px_rgba(16,43,80,0.06)]">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium uppercase tracking-wider text-[#526277]">
          {label}
        </span>
        {badge}
      </div>
      <div className="mt-2 text-2xl font-semibold tracking-tight text-[#102B50] tabular-nums">
        {value}
      </div>
      <p className="mt-1 text-xs text-[#526277]">{caption}</p>
    </div>
  );
}

export function AlertBanner({
  title,
  message,
  tone = "info",
}: {
  title: string;
  message: string;
  tone?: "info" | "warning" | "danger" | "gold";
}) {
  const styles = {
    info: "border-[#BDD3F5] bg-[#E8F0FC] text-[#102B50]",
    warning: "border-[#F2D5A7] bg-[#FDF3E4] text-[#7A4B0C]",
    danger: "border-[#F2B8B8] bg-[#FCEAEA] text-[#8A1F1F]",
    gold: "border-[#E2BC72] bg-[#FAF3E3] text-[#102B50]",
  }[tone];

  return (
    <div role="status" className={`rounded-[10px] border px-4 py-3 text-sm ${styles}`}>
      <p className="font-semibold">{title}</p>
      <p className="mt-0.5 text-xs opacity-90">{message}</p>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-[12px] border border-dashed border-[#D3DCE6] bg-[#F4F7FA] px-6 py-10 text-center">
      <h3 className="text-sm font-semibold text-[#253447]">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-[#526277]">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function LoadingSkeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-3" aria-busy="true" aria-label="Loading content">
      {Array.from({ length: rows }).map((_, idx) => (
        <div
          key={idx}
          className="h-12 w-full animate-pulse rounded-[8px] bg-[#E9EEF4]"
        />
      ))}
    </div>
  );
}

export function ErrorState({
  title = "Unable to load data",
  message,
  requestId,
  onRetry,
}: {
  title?: string;
  message: string;
  requestId?: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="rounded-[12px] border border-[#F2B8B8] bg-[#FCEAEA] p-5 text-sm text-[#8A1F1F]"
    >
      <p className="font-semibold">{title}</p>
      <p className="mt-1 text-xs">{message}</p>
      {requestId && (
        <p className="mt-1 font-mono text-[11px] opacity-80">Reference: {requestId}</p>
      )}
      {onRetry && (
        <div className="mt-3">
          <Button variant="outline" onClick={onRetry}>
            Retry
          </Button>
        </div>
      )}
    </div>
  );
}


export type VerificationStatusValue =
  | "unsubmitted"
  | "submitted"
  | "under_review"
  | "verified"
  | "rejected"
  | "suspended"
  | "expired";

const VERIFICATION_STATUS_META: Record<
  VerificationStatusValue,
  { label: string; tone: BadgeTone }
> = {
  unsubmitted: { label: "Not Submitted", tone: "neutral" },
  submitted: { label: "Submitted", tone: "info" },
  under_review: { label: "Under Review", tone: "warning" },
  verified: { label: "Verified", tone: "success" },
  rejected: { label: "Rejected", tone: "danger" },
  suspended: { label: "Suspended", tone: "danger" },
  expired: { label: "Expired", tone: "warning" },
};

export function VerificationStatusPill({ status }: { status: string }) {
  const meta =
    VERIFICATION_STATUS_META[status as VerificationStatusValue] ?? {
      label: status,
      tone: "neutral" as BadgeTone,
    };
  return <StatusBadge label={meta.label} tone={meta.tone} />;
}

export interface TextInputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label: string;
  hint?: string;
  error?: string;
}

export function TextInput({
  label,
  hint,
  error,
  id,
  className = "",
  ...rest
}: TextInputProps) {
  const inputId = id ?? `dph-input-${label.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`;
  return (
    <div className="space-y-1.5">
      <label htmlFor={inputId} className="block text-xs font-semibold text-[#253447]">
        {label}
      </label>
      <input
        id={inputId}
        className={`w-full rounded-[8px] border bg-white px-3.5 py-2.5 text-sm text-[#253447] placeholder-[#526277]/60 transition-colors focus:outline-none focus:ring-2 ${
          error
            ? "border-[#B83232] focus:ring-[#B83232]/30"
            : "border-[#D3DCE6] focus:border-[#102B50] focus:ring-[#102B50]/20"
        } ${className}`}
        aria-invalid={Boolean(error)}
        {...rest}
      />
      {hint && !error && <p className="text-[11px] text-[#526277]">{hint}</p>}
      {error && <p className="text-[11px] font-medium text-[#B83232]">{error}</p>}
    </div>
  );
}

export interface SelectInputProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  label: string;
  options: readonly { value: string; label: string }[];
  hint?: string;
}

export function SelectInput({
  label,
  options,
  hint,
  id,
  className = "",
  ...rest
}: SelectInputProps) {
  const selectId = id ?? `dph-select-${label.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`;
  return (
    <div className="space-y-1.5">
      <label htmlFor={selectId} className="block text-xs font-semibold text-[#253447]">
        {label}
      </label>
      <select
        id={selectId}
        className={`w-full rounded-[8px] border border-[#D3DCE6] bg-white px-3.5 py-2.5 text-sm text-[#253447] focus:border-[#102B50] focus:outline-none focus:ring-2 focus:ring-[#102B50]/20 ${className}`}
        {...rest}
      >
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
      {hint && <p className="text-[11px] text-[#526277]">{hint}</p>}
    </div>
  );
}

export interface TextareaInputProps
  extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  label: string;
  hint?: string;
}

export function TextareaInput({
  label,
  hint,
  id,
  className = "",
  ...rest
}: TextareaInputProps) {
  const areaId = id ?? `dph-area-${label.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`;
  return (
    <div className="space-y-1.5">
      <label htmlFor={areaId} className="block text-xs font-semibold text-[#253447]">
        {label}
      </label>
      <textarea
        id={areaId}
        className={`w-full rounded-[8px] border border-[#D3DCE6] bg-white px-3.5 py-2.5 text-sm text-[#253447] focus:border-[#102B50] focus:outline-none focus:ring-2 focus:ring-[#102B50]/20 ${className}`}
        {...rest}
      />
      {hint && <p className="text-[11px] text-[#526277]">{hint}</p>}
    </div>
  );
}


const PROJECT_STATUS_META: Record<string, { label: string; tone: BadgeTone }> = {
  draft: { label: "Draft", tone: "neutral" },
  submitted: { label: "Submitted", tone: "info" },
  under_review: { label: "Under Review", tone: "warning" },
  awaiting_proposals: { label: "Awaiting Proposals", tone: "gold" },
  proposal_received: { label: "Proposal Received", tone: "info" },
  awaiting_approval: { label: "Awaiting Approval", tone: "warning" },
  contract_preparation: { label: "Contract Preparation", tone: "gold" },
  awaiting_funding: { label: "Awaiting Partner Funding", tone: "warning" },
  active: { label: "Active Execution", tone: "success" },
  inspection_pending: { label: "Inspection Pending", tone: "warning" },
  awaiting_milestone_approval: { label: "Awaiting Milestone Approval", tone: "gold" },
  payment_processing: { label: "Payment Processing", tone: "info" },
  on_hold: { label: "On Hold", tone: "warning" },
  disputed: { label: "Disputed", tone: "danger" },
  completed: { label: "Completed", tone: "success" },
  cancelled: { label: "Cancelled", tone: "danger" },
};

export function ProjectStatusPill({ status }: { status: string }) {
  const meta = PROJECT_STATUS_META[status] ?? { label: status, tone: "neutral" as BadgeTone };
  return <StatusBadge label={meta.label} tone={meta.tone} />;
}


const EVIDENCE_STAGE_META: Record<string, { label: string; tone: BadgeTone }> = {
  document_uploaded: { label: "1. Document Uploaded (Unverified)", tone: "neutral" },
  check_requested: { label: "2. Specialist Check Requested", tone: "info" },
  check_completed: { label: "3. Specialist Check Completed", tone: "warning" },
  independently_confirmed: { label: "4. Independently Confirmed", tone: "success" },
};

export function EvidenceStagePill({ stage }: { stage: string }) {
  const meta = EVIDENCE_STAGE_META[stage] ?? { label: stage, tone: "neutral" as BadgeTone };
  return <StatusBadge label={meta.label} tone={meta.tone} />;
}

const RISK_META: Record<string, { label: string; tone: BadgeTone }> = {
  unassessed: { label: "Risk: Unassessed", tone: "neutral" },
  low: { label: "Risk: Low", tone: "success" },
  moderate: { label: "Risk: Moderate (Caveats)", tone: "gold" },
  elevated: { label: "Risk: Elevated", tone: "warning" },
  high_do_not_proceed: { label: "Risk: High — Do Not Acquire", tone: "danger" },
};

export function RiskClassificationPill({ risk }: { risk: string }) {
  const meta = RISK_META[risk] ?? { label: risk, tone: "neutral" as BadgeTone };
  return <StatusBadge label={meta.label} tone={meta.tone} />;
}

const MILESTONE_STATUS_META: Record<string, { label: string; tone: BadgeTone }> = {
  planned: { label: "Planned", tone: "neutral" },
  in_progress: { label: "In Progress", tone: "info" },
  work_submitted: { label: "Work Submitted (Awaiting Inspection)", tone: "warning" },
  inspection_scheduled: { label: "Independent Inspection Scheduled", tone: "info" },
  inspected_defects_noted: { label: "Defects Noted — Reinspection Required", tone: "danger" },
  inspection_approved: { label: "Inspection Approved", tone: "gold" },
  investor_approved: { label: "Investor Approved (Ready for Payout Gate)", tone: "success" },
  payment_authorized: { label: "Payment Authorized", tone: "info" },
  payment_confirmed: { label: "Disbursed & Confirmed", tone: "success" },
};

export function MilestoneStatusPill({ status }: { status: string }) {
  const meta = MILESTONE_STATUS_META[status] ?? { label: status, tone: "neutral" as BadgeTone };
  return <StatusBadge label={meta.label} tone={meta.tone} />;
}


const PAYMENT_STATUS_META: Record<string, { label: string; tone: BadgeTone }> = {
  payment_authorized: { label: "Stage 5: Payment Authorized", tone: "gold" },
  instruction_submitted: { label: "Stage 6: Submitted to Partner Bank", tone: "info" },
  payment_confirmed: { label: "Stage 7: Partner Settlement Confirmed", tone: "success" },
  reconciled: { label: "Stage 8: Statement Reconciled", tone: "success" },
  failed: { label: "Settlement Failed (Contra-Reversed)", tone: "danger" },
  reversed: { label: "Reversed / Refunded", tone: "warning" },
};

export function PaymentInstructionStatusPill({ status }: { status: string }) {
  const meta = PAYMENT_STATUS_META[status] ?? { label: status, tone: "neutral" as BadgeTone };
  return <StatusBadge label={meta.label} tone={meta.tone} />;
}

const RECONCILIATION_META: Record<string, { label: string; tone: BadgeTone }> = {
  matched: { label: "Matched (0.0000 Variance)", tone: "success" },
  exception_flagged: { label: "Variance Exception Flagged", tone: "danger" },
  resolved: { label: "Exception Resolved", tone: "info" },
};

export function ReconciliationStatusPill({ status }: { status: string }) {
  const meta = RECONCILIATION_META[status] ?? { label: status, tone: "neutral" as BadgeTone };
  return <StatusBadge label={meta.label} tone={meta.tone} />;
}
