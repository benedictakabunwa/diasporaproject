import React from "react";
import {
  AlertBanner,
  AppShell,
  Button,
  Card,
  EmptyState,
  KpiCard,
  StatusBadge,
} from "@dph/design-system";
import { formatDecimalMoney, parseDecimalMoney } from "@dph/shared-utils";

const INVESTOR_NAV = [
  { label: "Portfolio Overview", href: "/", active: true },
  { label: "Projects, Budgets & Contracts", href: "/projects" },
  { label: "Budgets & Double-Entry Ledger", href: "/finances", badge: "Phase 5" },
  { label: "Property Due Diligence & Vault", href: "/due-diligence" },
  { label: "BOQs, Milestones & Inspections", href: "/milestones" },
  { label: "Messages, Alerts & Disputes", href: "/communications" },
  { label: "AI Advisory Assistant", href: "/ai-assistant" },
  { label: "Verified Professionals", href: "/professionals" },
  { label: "Identity Verification & MFA", href: "/onboarding/kyc" },
  { label: "Sign In", href: "/auth/login" },
] as const;

export default function InvestorDashboardPage() {
  const zeroNgn = formatDecimalMoney(parseDecimalMoney("0.0000", "NGN"));

  return (
    <AppShell
      portal="investor"
      navItems={INVESTOR_NAV}
      headerActions={<Button variant="gold">Initiate New Project</Button>}
    >
      <div className="space-y-6">
        <AlertBanner
          tone="gold"
          title="Non-Custodial Financial Governance (Sandbox Environment)"
          message="All project funds are held and disbursed exclusively by licensed banking partners after independent inspection and your explicit authorization. Live payments remain disabled in Phase 1."
        />

        <section
          aria-label="Portfolio Key Performance Indicators"
          className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
        >
          <KpiCard
            label="Active Projects"
            value="0"
            caption="No projects initiated yet"
            badge={<StatusBadge label="Nigeria (NG)" tone="info" />}
          />
          <KpiCard
            label="Approved Project Budgets"
            value={zeroNgn}
            caption="Multi-currency ledger (NGN baseline)"
          />
          <KpiCard
            label="Milestones Awaiting Approval"
            value="0"
            caption="Requires independent inspection report"
          />
          <KpiCard
            label="Pending Decisions"
            value="0"
            caption="Identity verification required in Phase 2"
            badge={<StatusBadge label="Action Next" tone="warning" />}
          />
        </section>

        <div className="grid gap-6 lg:grid-cols-3">
          <Card
            className="lg:col-span-2"
            title="Active Diaspora Projects"
            subtitle="Track land due diligence, construction BOQs, inspections, and milestone disbursements."
          >
            <EmptyState
              title="No active projects in your portfolio"
              description="Start a Land & Property Acquisition due-diligence request or a Residential Construction project in Nigeria with verified local lawyers, surveyors, engineers, and independent inspectors."
              action={<Button variant="primary">Create Project Request</Button>}
            />
          </Card>

          <Card
            title="MVP Launch Categories"
            subtitle="Structured execution workflows for Nigeria (initial market)"
          >
            <div className="space-y-3 text-sm">
              <div className="rounded-[10px] border border-[#D3DCE6] p-3.5">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[#102B50]">
                    1. Land & Property Acquisition
                  </span>
                  <StatusBadge label="MVP 1" tone="success" />
                </div>
                <p className="mt-1 text-xs text-[#526277]">
                  Title review, registry search records, SURCON survey charting, physical inspection,
                  and NBA legal opinion.
                </p>
              </div>

              <div className="rounded-[10px] border border-[#D3DCE6] p-3.5">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[#102B50]">2. Residential Construction</span>
                  <StatusBadge label="MVP 2" tone="success" />
                </div>
                <p className="mt-1 text-xs text-[#526277]">
                  Architectural/COREN drawings, NIQS Bills of Quantities, milestone schedules, and
                  conflict-free independent site inspections.
                </p>
              </div>

              <div className="rounded-[10px] border border-dashed border-[#D3DCE6] bg-[#F4F7FA] p-3.5">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[#526277]">3. Business Establishment</span>
                  <StatusBadge label="Post-MVP" tone="neutral" />
                </div>
                <p className="mt-1 text-xs text-[#526277]">
                  Feasibility, CAC coordination, equipment procurement, and operational readiness.
                </p>
              </div>
            </div>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
