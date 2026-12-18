"use client";

import React, { useEffect, useState } from "react";
import {
  AlertBanner,
  AppShell,
  Button,
  Card,
  EmptyState,
  ErrorState,
  KpiCard,
  LoadingSkeleton,
  PaymentInstructionStatusPill,
  SelectInput,
  StatusBadge,
  TextInput,
} from "@dph/design-system";
import {
  createPhase3ProjectsApi,
  createPhase4ExecutionApi,
  createPhase5FinanceApi,
  DphApiClient,
  DphApiClientError,
  LedgerTransactionItemDto,
  MilestoneItemDto,
  PaymentInstructionItemDto,
  ProjectFinancialSummaryDto,
  ProjectSummaryItemDto,
  ReceiptItemDto,
} from "@dph/api-client";
import {
  formatDecimalMoney,
  parseDecimalMoney,
  SupportedCurrencyCode,
} from "@dph/shared-utils";

const FINANCES_NAV = [
  { label: "Portfolio Overview", href: "/" },
  { label: "Projects, Budgets & Contracts", href: "/projects" },
  { label: "Budgets & Double-Entry Ledger", href: "/finances", active: true },
  { label: "Property Due Diligence & Vault", href: "/due-diligence" },
  { label: "BOQs, Milestones & Inspections", href: "/milestones" },
  { label: "Verified Professionals", href: "/professionals" },
] as const;

function fmt(amount: string | undefined, currency = "NGN"): string {
  if (!amount) return "—";
  try {
    return formatDecimalMoney(parseDecimalMoney(amount, currency as SupportedCurrencyCode));
  } catch {
    return `${amount} ${currency}`;
  }
}

export default function InvestorFinancialLedgerPage() {
  const [projects, setProjects] = useState<ProjectSummaryItemDto[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [summary, setSummary] = useState<ProjectFinancialSummaryDto | null>(null);
  const [ledger, setLedger] = useState<LedgerTransactionItemDto[]>([]);
  const [payments, setPayments] = useState<PaymentInstructionItemDto[]>([]);
  const [receipts, setReceipts] = useState<ReceiptItemDto[]>([]);
  const [milestones, setMilestones] = useState<MilestoneItemDto[]>([]);

  const [fundingAmount, setFundingAmount] = useState("40000000.00");
  const [partnerRef, setPartnerRef] = useState("SBX-DEP-NGN-001");
  const [remitCurr, setRemitCurr] = useState("GBP");
  const [fxRate, setFxRate] = useState("2050.0000");
  const [beneficiaryUserId, setBeneficiaryUserId] = useState("");

  const [isLoading, setIsLoading] = useState(true);
  const [isPosting, setIsPosting] = useState(false);
  const [error, setError] = useState<{ message: string; requestId?: string } | null>(null);

  function buildClient() {
    return new DphApiClient({
      baseUrl: process.env.NEXT_PUBLIC_API_BASE_URL,
      getAccessToken: () =>
        typeof window !== "undefined" ? sessionStorage.getItem("dph_access_token") : null,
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
        await loadProjectFinance(projs[0].project_id);
      }
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsLoading(false);
    }
  }

  async function loadProjectFinance(projectId: string) {
    try {
      const client = buildClient();
      const finApi = createPhase5FinanceApi(client);
      const execApi = createPhase4ExecutionApi(client);
      const [sum, txs, pays, rcps, ms] = await Promise.all([
        finApi.getProjectFinancialSummary(projectId),
        finApi.listProjectLedger(projectId),
        finApi.listProjectPayments(projectId),
        finApi.listProjectReceipts(projectId),
        execApi.listProjectMilestones(projectId),
      ]);
      setSummary(sum);
      setLedger(txs);
      setPayments(pays);
      setReceipts(rcps);
      setMilestones(ms);
      const firstSub = ms.find((m) => m.last_submitted_by_user_id)?.last_submitted_by_user_id;
      if (firstSub && !beneficiaryUserId) setBeneficiaryUserId(firstSub);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  useEffect(() => {
    void loadInitial();
  }, []);

  async function handleRecordFunding(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedProjectId || !summary) return;
    setError(null);
    setIsPosting(true);
    try {
      await createPhase5FinanceApi(buildClient()).recordPartnerFunding(
        selectedProjectId,
        `idem_fund_${crypto.randomUUID()}`,
        {
          amount: fundingAmount,
          currency_code: summary.currency_code,
          partner_deposit_reference: partnerRef,
          original_remittance_currency: remitCurr || undefined,
          recorded_exchange_rate: fxRate || undefined,
        }
      );
      await loadProjectFinance(selectedProjectId);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsPosting(false);
    }
  }

  async function handleAuthorizePayout(milestoneId: string) {
    if (!selectedProjectId || !beneficiaryUserId) return;
    setError(null);
    try {
      await createPhase5FinanceApi(buildClient()).authorizeMilestonePayment(
        milestoneId,
        `idem_pay_${crypto.randomUUID()}`,
        beneficiaryUserId
      );
      await loadProjectFinance(selectedProjectId);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  const curr = summary?.currency_code ?? "NGN";

  return (
    <AppShell portal="investor" navItems={FINANCES_NAV}>
      <div className="space-y-6">
        <AlertBanner
          tone="gold"
          title="Non-Custodial Financial Architecture — SANDBOX BANK SIMULATOR ACTIVE"
          message="Diaspora Project Hub does not hold deposits or operate as an unlicensed bank. Live fund handling is disabled (LIVE_PAYMENTS_ENABLED = false). Every sandbox journal entry and payment instruction is explicitly tagged [SANDBOX] and never represented as a real bank transfer."
        />

        {error && (
          <ErrorState
            title="Financial ledger notice"
            message={error.message}
            requestId={error.requestId}
            onRetry={() => void loadInitial()}
          />
        )}

        {projects.length > 0 && (
          <Card title="Select Project Financial Ledger">
            <SelectInput
              label="Monitored Project (Single-Currency Ledger)"
              options={projects.map((p) => ({
                value: p.project_id,
                label: `${p.project_code} — ${p.title} (${p.currency_code})`,
              }))}
              value={selectedProjectId}
              onChange={(e) => {
                setSelectedProjectId(e.target.value);
                void loadProjectFinance(e.target.value);
              }}
            />
          </Card>
        )}

        {summary && (
          <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <KpiCard
              label="Partner Custody Mirror"
              value={fmt(summary.partner_custody_balance, curr)}
              caption="Confirmed funds at partner bank"
              badge={
                <StatusBadge
                  label={summary.is_accounting_equation_balanced ? "Balanced" : "Imbalance!"}
                  tone={summary.is_accounting_equation_balanced ? "success" : "danger"}
                />
              }
            />
            <KpiCard
              label="Unreserved Funding Pool"
              value={fmt(summary.unreserved_funding_equity, curr)}
              caption="Available for milestone authorization"
            />
            <KpiCard
              label="Authorized Milestone Payable"
              value={fmt(summary.authorized_milestone_payable, curr)}
              caption="Awaiting partner bank settlement"
            />
            <KpiCard
              label="Confirmed Disbursed"
              value={fmt(summary.disbursed_budget_amount, curr)}
              caption={`Receipts issued (${receipts.length})`}
              badge={<StatusBadge label="SANDBOX" tone="gold" />}
            />
          </section>
        )}

        <div className="grid gap-6 lg:grid-cols-2">
          <Card
            title="Record Partner Funding Confirmation (Sandbox)"
            subtitle="Posts balanced DR partner_custody_mirror / CR project_funding_equity"
          >
            {!selectedProjectId ? (
              <EmptyState
                title="Select an active project"
                description="Initiate and open a project first to record sandbox partner funding."
              />
            ) : (
              <form onSubmit={handleRecordFunding} className="space-y-3.5">
                <div className="grid gap-3 sm:grid-cols-2">
                  <TextInput
                    label={`Confirmed Deposit Amount (${curr})`}
                    required
                    value={fundingAmount}
                    onChange={(e) => setFundingAmount(e.target.value)}
                  />
                  <TextInput
                    label="Partner Deposit Reference"
                    required
                    value={partnerRef}
                    onChange={(e) => setPartnerRef(e.target.value)}
                  />
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <TextInput
                    label="Original Diaspora Currency (Optional FX Snapshot)"
                    value={remitCurr}
                    onChange={(e) => setRemitCurr(e.target.value)}
                    placeholder="GBP"
                  />
                  <TextInput
                    label="Recorded Exchange Rate"
                    value={fxRate}
                    onChange={(e) => setFxRate(e.target.value)}
                    placeholder="2050.0000"
                  />
                </div>
                <Button type="submit" variant="primary" isLoading={isPosting}>
                  Post Idempotent Sandbox Funding Entry
                </Button>
              </form>
            )}
          </Card>

          <Card
            title="8-Stage Milestone Payment Authorization Gate"
            subtitle="Unlocks strictly after Independent Inspection + Investor Milestone Approval"
          >
            <div className="space-y-3 text-xs">
              <TextInput
                label="Assigned Beneficiary Professional User ID"
                value={beneficiaryUserId}
                onChange={(e) => setBeneficiaryUserId(e.target.value)}
                placeholder="UUID of assigned Contractor / Specialist"
              />
              {milestones.filter((m) => m.status === "investor_approved").length === 0 ? (
                <EmptyState
                  title="No Investor-Approved milestones awaiting payout"
                  description="Milestones must complete Independent Inspection (Stage 3) and Investor Approval (Stage 4) before payment instruction creation (Stage 5)."
                />
              ) : (
                milestones
                  .filter((m) => m.status === "investor_approved")
                  .map((m) => (
                    <div
                      key={m.milestone_id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-[8px] border border-[#D3DCE6] p-3"
                    >
                      <div>
                        <p className="font-semibold text-[#102B50]">
                          #{m.sequence_number}. {m.title}
                        </p>
                        <p className="tabular-nums text-[#526277]">
                          {fmt(m.allocated_amount, m.currency_code)}
                        </p>
                      </div>
                      <Button
                        variant="gold"
                        onClick={() => void handleAuthorizePayout(m.milestone_id)}
                      >
                        Authorize & Submit Instruction
                      </Button>
                    </div>
                  ))
              )}

              {payments.length > 0 && (
                <div className="space-y-2 border-t border-[#E9EEF4] pt-3">
                  <p className="font-semibold text-[#102B50]">
                    Payment Instructions ({payments.length})
                  </p>
                  {payments.map((pi) => (
                    <div
                      key={pi.instruction_id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-[8px] bg-[#F4F7FA] p-2.5"
                    >
                      <div>
                        <p className="font-mono text-[11px] font-semibold text-[#102B50]">
                          {pi.instruction_number} {pi.is_sandbox ? "[SANDBOX]" : ""}
                        </p>
                        <p className="tabular-nums text-[#526277]">
                          {fmt(pi.amount, pi.currency_code)} • Ref: {pi.partner_reference ?? "—"}
                        </p>
                      </div>
                      <PaymentInstructionStatusPill status={pi.status} />
                    </div>
                  ))}
                </div>
              )}
            </div>
          </Card>
        </div>

        <Card
          title={`Immutable Double-Entry Accounting Ledger (${ledger.length} Journal Postings)`}
          subtitle="Append-only PostgreSQL journal • Every transaction enforces SUM(DEBIT) == SUM(CREDIT)"
        >
          {isLoading ? (
            <LoadingSkeleton rows={3} />
          ) : ledger.length === 0 ? (
            <EmptyState
              title="No journal transactions recorded yet"
              description="Partner funding confirmations, milestone payment reservations, settlements, and contra-entry reversals are permanently recorded here."
            />
          ) : (
            <div className="space-y-3 text-xs">
              {ledger.map((tx) => (
                <div
                  key={tx.transaction_id}
                  className="rounded-[10px] border border-[#D3DCE6] p-4 space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-[#102B50]">{tx.description}</span>
                    <div className="flex items-center gap-2">
                      {tx.is_sandbox && <StatusBadge label="SANDBOX LEDGER" tone="gold" />}
                      <StatusBadge label={tx.transaction_type} tone="info" />
                    </div>
                  </div>
                  <div className="divide-y divide-[#E9EEF4] rounded-[8px] bg-[#F4F7FA] px-3 py-1">
                    {tx.entries.map((e) => (
                      <div
                        key={e.entry_id}
                        className="flex items-center justify-between py-1.5 font-mono text-[11px]"
                      >
                        <span>
                          <strong>{e.entry_side}</strong> — {e.account_type}
                        </span>
                        <span className="tabular-nums font-semibold text-[#102B50]">
                          {fmt(e.amount, e.currency_code)}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </AppShell>
  );
}
