"use client";

import React, { useEffect, useState } from "react";
import {
  AlertBanner,
  AppShell,
  Button,
  Card,
  EmptyState,
  ErrorState,
  LoadingSkeleton,
  PaymentInstructionStatusPill,
  SelectInput,
  StatusBadge,
  TextareaInput,
  TextInput,
} from "@dph/design-system";
import {
  createPhase3ProjectsApi,
  createPhase5FinanceApi,
  DphApiClient,
  DphApiClientError,
  PaymentInstructionItemDto,
  ProjectSummaryItemDto,
} from "@dph/api-client";

const PROF_PAYOUTS_NAV = [
  { label: "Operations Workspace", href: "/" },
  { label: "Invoices & Payout Status", href: "/payouts", active: true },
  { label: "Execution, Milestones & Inspections", href: "/execution" },
  { label: "RFP Opportunities & Quotations", href: "/opportunities" },
  { label: "Credentials & Licences", href: "/onboarding/credentials" },
] as const;

export default function ProfessionalInvoicesAndPayoutsPage() {
  const [projects, setProjects] = useState<ProjectSummaryItemDto[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [payments, setPayments] = useState<PaymentInstructionItemDto[]>([]);
  const [invoiceAmount, setInvoiceAmount] = useState("15500000.00");
  const [invoiceDesc, setInvoiceDesc] = useState("");
  const [submittedInvNum, setSubmittedInvNum] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<{ message: string; requestId?: string } | null>(null);

  function buildClient() {
    return new DphApiClient({
      baseUrl: process.env.NEXT_PUBLIC_API_BASE_URL,
      getAccessToken: () =>
        typeof window !== "undefined"
          ? sessionStorage.getItem("dph_prof_access_token")
          : null,
    });
  }

  async function loadInitial() {
    setIsLoading(true);
    setError(null);
    try {
      const projs = await createPhase3ProjectsApi(buildClient()).listMyProjects();
      setProjects(projs);
      if (projs[0]) {
        setSelectedProjectId(projs[0].project_id);
        const pays = await createPhase5FinanceApi(buildClient()).listProjectPayments(
          projs[0].project_id
        );
        setPayments(pays);
      }
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    void loadInitial();
  }, []);

  async function handleInvoiceSubmit(e: React.FormEvent) {
    e.preventDefault();
    const proj = projects.find((p) => p.project_id === selectedProjectId);
    if (!proj) return;
    setError(null);
    setSubmittedInvNum(null);
    try {
      const inv = await createPhase5FinanceApi(buildClient()).submitInvoice(proj.project_id, {
        amount: invoiceAmount,
        currency_code: proj.currency_code,
        description: invoiceDesc,
      });
      setSubmittedInvNum(inv.invoice_number);
      setInvoiceDesc("");
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  return (
    <AppShell portal="professional" navItems={PROF_PAYOUTS_NAV}>
      <div className="space-y-6">
        <AlertBanner
          tone="info"
          title="Licensed Partner Settlement Tracking (Sandbox Mode)"
          message="Submitting a milestone or invoice never triggers automatic fund release. Disbursements execute through licensed banking partners only after independent inspection and Diaspora Investor authorization."
        />

        {submittedInvNum && (
          <AlertBanner
            tone="gold"
            title="Milestone Invoice Recorded"
            message={`Invoice ${submittedInvNum} attached to the project financial record.`}
          />
        )}

        {error && (
          <ErrorState
            title="Payout workspace notice"
            message={error.message}
            requestId={error.requestId}
            onRetry={() => void loadInitial()}
          />
        )}

        {projects.length > 0 && (
          <Card title="Select Assigned Project">
            <SelectInput
              label="Project Assignment"
              options={projects.map((p) => ({
                value: p.project_id,
                label: `${p.project_code} — ${p.title} (${p.currency_code})`,
              }))}
              value={selectedProjectId}
              onChange={(e) => {
                setSelectedProjectId(e.target.value);
                void createPhase5FinanceApi(buildClient())
                  .listProjectPayments(e.target.value)
                  .then(setPayments);
              }}
            />
          </Card>
        )}

        <div className="grid gap-6 lg:grid-cols-2">
          <Card
            title="Submit Milestone Invoice"
            subtitle="Exact Decimal billing matched to project currency"
          >
            {!selectedProjectId ? (
              <EmptyState
                title="No assigned projects"
                description="Sign in with an assigned Verified Professional account to submit milestone invoices."
              />
            ) : (
              <form onSubmit={handleInvoiceSubmit} className="space-y-3.5">
                <TextInput
                  label="Invoice Amount (Exact Decimal)"
                  required
                  value={invoiceAmount}
                  onChange={(e) => setInvoiceAmount(e.target.value)}
                />
                <TextareaInput
                  label="Milestone & Deliverable Reference"
                  required
                  rows={3}
                  value={invoiceDesc}
                  onChange={(e) => setInvoiceDesc(e.target.value)}
                  placeholder="Milestone #1 — Substructure & Raft Foundation per approved BOQ..."
                />
                <Button type="submit" variant="primary">
                  Submit Invoice
                </Button>
              </form>
            )}
          </Card>

          <Card
            title={`Milestone Payment Instructions (${payments.length})`}
            subtitle="Live 8-stage payout & partner bank settlement tracking"
          >
            {isLoading ? (
              <LoadingSkeleton rows={3} />
            ) : payments.length === 0 ? (
              <EmptyState
                title="No payment instructions issued yet"
                description="Authorized milestone payouts and partner bank references appear here."
              />
            ) : (
              <div className="space-y-2.5 text-xs">
                {payments.map((pi) => (
                  <div
                    key={pi.instruction_id}
                    className="rounded-[8px] border border-[#D3DCE6] p-3 space-y-1.5"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-semibold text-[#102B50]">
                        {pi.instruction_number}
                      </span>
                      {pi.is_sandbox && <StatusBadge label="SANDBOX" tone="gold" />}
                    </div>
                    <p className="tabular-nums text-[#253447]">
                      Amount: <strong>{pi.amount} {pi.currency_code}</strong> • Partner Ref:{" "}
                      {pi.partner_reference ?? "—"}
                    </p>
                    <PaymentInstructionStatusPill status={pi.status} />
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
