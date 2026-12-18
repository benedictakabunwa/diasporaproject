"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertBanner,
  AppShell,
  Button,
  Card,
  EmptyState,
  ErrorState,
  KpiCard,
  LoadingSkeleton,
  ReconciliationStatusPill,
  StatusBadge,
  TextInput,
} from "@dph/design-system";
import {
  AdminFinancialGovernanceReportDto,
  createPhase5FinanceApi,
  DphApiClient,
  DphApiClientError,
  ReconciliationItemDto,
} from "@dph/api-client";

const ADMIN_RECONCILIATION_NAV = [
  { label: "Operations Command", href: "/" },
  { label: "Financial Reconciliation & Ledger", href: "/reconciliation", active: true },
  { label: "Inspections & Due Diligence QA", href: "/inspections" },
  { label: "Project Intake & Categories", href: "/projects" },
  { label: "KYC & Licence Verification", href: "/verifications" },
] as const;

export default function AdminFinancialReconciliationPage() {
  const [report, setReport] = useState<AdminFinancialGovernanceReportDto | null>(null);
  const [reconciliations, setReconciliations] = useState<ReconciliationItemDto[]>([]);
  const [instructionId, setInstructionId] = useState("");
  const [stmtRef, setStmtRef] = useState("STMT-SBX-2026-01");
  const [stmtAmount, setStmtAmount] = useState("");
  const [currency, setCurrency] = useState("NGN");
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<{ message: string; requestId?: string } | null>(null);

  function buildClient() {
    return new DphApiClient({
      baseUrl: process.env.NEXT_PUBLIC_API_BASE_URL,
      getAccessToken: () =>
        typeof window !== "undefined"
          ? sessionStorage.getItem("dph_admin_access_token")
          : null,
    });
  }

  async function loadFinanceGovernance() {
    setIsLoading(true);
    setError(null);
    try {
      const api = createPhase5FinanceApi(buildClient());
      const [rep, recs] = await Promise.all([
        api.getAdminFinancialReport(),
        api.listReconciliations(),
      ]);
      setReport(rep);
      setReconciliations(recs);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      } else {
        setError({
          message:
            "Sign in with a Finance Officer, Compliance Officer, or Admin account to inspect financial reconciliation.",
        });
      }
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    void loadFinanceGovernance();
  }, []);

  async function handleReconcile(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await createPhase5FinanceApi(buildClient()).reconcilePaymentInstruction({
        payment_instruction_id: instructionId,
        statement_reference: stmtRef,
        statement_amount: stmtAmount,
        currency_code: currency,
      });
      setInstructionId("");
      setStmtAmount("");
      await loadFinanceGovernance();
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  return (
    <AppShell
      portal="admin"
      navItems={ADMIN_RECONCILIATION_NAV}
      headerActions={
        <Link href="/auth/login">
          <Button variant="primary">Finance Officer Sign In</Button>
        </Link>
      }
    >
      <div className="space-y-6">
        <AlertBanner
          tone="info"
          title={`Regulatory Killswitch Enforced: LIVE_PAYMENTS_ENABLED = ${String(
            report?.live_payments_enabled ?? false
          )}`}
          message="All balances are aggregated strictly per ISO currency without mixing. Reversals use immutable contra-entries (reverses_transaction_id) rather than editing historical ledger records."
        />

        {error && (
          <ErrorState
            title="Financial oversight notice"
            message={error.message}
            requestId={error.requestId}
            onRetry={() => void loadFinanceGovernance()}
          />
        )}

        {report && (
          <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <KpiCard
              label="Provider Mode"
              value={report.payment_provider_mode.toUpperCase()}
              caption="Replaceable partner adapter"
              badge={<StatusBadge label="Non-Custodial" tone="gold" />}
            />
            <KpiCard
              label="Ledger Transactions"
              value={String(report.total_ledger_transactions)}
              caption="Append-only double-entry postings"
            />
            <KpiCard
              label="Payment Instructions"
              value={String(report.total_payment_instructions)}
              caption="Idempotency-protected instructions"
            />
            <KpiCard
              label="Reconciliation Exceptions"
              value={String(report.open_reconciliation_exceptions)}
              caption="Flagged statement variances"
              badge={
                <StatusBadge
                  label={report.open_reconciliation_exceptions === 0 ? "Clear" : "Action Needed"}
                  tone={report.open_reconciliation_exceptions === 0 ? "success" : "danger"}
                />
              }
            />
          </section>
        )}

        <div className="grid gap-6 lg:grid-cols-2">
          <Card
            title="Match Partner Bank Statement Line (Stage 8)"
            subtitle="Computes exact Decimal variance against confirmed PaymentInstruction"
          >
            <form onSubmit={handleReconcile} className="space-y-3.5">
              <TextInput
                label="Payment Instruction UUID"
                required
                value={instructionId}
                onChange={(e) => setInstructionId(e.target.value)}
                placeholder="UUID of payment_confirmed instruction"
              />
              <div className="grid gap-3 sm:grid-cols-3">
                <TextInput
                  label="Statement Ref"
                  required
                  value={stmtRef}
                  onChange={(e) => setStmtRef(e.target.value)}
                />
                <TextInput
                  label="Statement Amount"
                  required
                  value={stmtAmount}
                  onChange={(e) => setStmtAmount(e.target.value)}
                  placeholder="15500000.0000"
                />
                <TextInput
                  label="Currency"
                  required
                  maxLength={3}
                  value={currency}
                  onChange={(e) => setCurrency(e.target.value.toUpperCase())}
                />
              </div>
              <Button type="submit" variant="primary">
                Run Statement Reconciliation
              </Button>
            </form>
          </Card>

          <Card
            title={`Reconciliation Audit Log (${reconciliations.length})`}
            subtitle="Matched settlements & flagged discrepancies"
          >
            {isLoading ? (
              <LoadingSkeleton rows={3} />
            ) : reconciliations.length === 0 ? (
              <EmptyState
                title="No reconciliations recorded yet"
                description="Completed Stage-8 statement matches and flagged exceptions appear here."
              />
            ) : (
              <div className="space-y-2.5 text-xs">
                {reconciliations.map((rec) => (
                  <div
                    key={rec.reconciliation_id}
                    className="rounded-[8px] border border-[#D3DCE6] p-3 space-y-1.5"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-semibold text-[#102B50]">
                        {rec.statement_reference} {rec.is_sandbox ? "[SANDBOX]" : ""}
                      </span>
                      <ReconciliationStatusPill status={rec.status} />
                    </div>
                    <p className="tabular-nums text-[#526277]">
                      Statement: {rec.statement_amount} {rec.currency_code} • Ledger:{" "}
                      {rec.ledger_amount} {rec.currency_code} • Variance:{" "}
                      <strong>{rec.variance_amount}</strong>
                    </p>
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
