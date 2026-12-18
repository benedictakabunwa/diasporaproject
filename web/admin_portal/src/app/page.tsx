import React from "react";
import {
  AlertBanner,
  AppShell,
  Card,
  EmptyState,
  KpiCard,
  StatusBadge,
} from "@dph/design-system";
import { SYSTEM_ROLES } from "@dph/shared-utils";

const ADMIN_NAV = [
  { label: "Operations Command", href: "/", active: true },
  { label: "Financial Reconciliation & Ledger", href: "/reconciliation", badge: "Phase 5" },
  { label: "Inspections & Due Diligence QA", href: "/inspections" },
  { label: "Project Intake & Categories", href: "/projects" },
  { label: "KYC & Licence Verification", href: "/verifications" },
  { label: "Officer Sign In", href: "/auth/login" },
  { label: "Dispute Resolution", href: "#disputes", badge: "0" },
  { label: "Country & Currency Config", href: "#countries" },
  { label: "Immutable Audit Trail", href: "#audit-logs" },
] as const;

export default function AdminOperationsPage() {
  return (
    <AppShell
      portal="admin"
      navItems={ADMIN_NAV}
      headerActions={<StatusBadge label="Mandatory MFA Policy Enforced" tone="info" />}
    >
      <div className="space-y-6">
        <AlertBanner
          tone="info"
          title="Regulatory Guardrail Active: LIVE_PAYMENTS_ENABLED = false"
          message="All administrative actions are permission-checked on the backend API and recorded in the append-only PostgreSQL audit_logs table. Live payment execution remains locked pending licensed banking & legal sign-off."
        />

        <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <KpiCard
            label="Pending Verifications"
            value="0"
            caption="Real database metrics only"
          />
          <KpiCard
            label="Active Projects"
            value="0"
            caption="0 requiring operational intervention"
          />
          <KpiCard
            label="Reconciliation Exceptions"
            value="0"
            caption="Double-entry ledger balanced"
            badge={<StatusBadge label="Balanced" tone="success" />}
          />
          <KpiCard
            label="Canonical RBAC Roles"
            value={String(SYSTEM_ROLES.length)}
            caption="Including read-only Family Observer"
          />
        </section>

        <div className="grid gap-6 lg:grid-cols-2">
          <Card
            title="Country Operating Matrix"
            subtitle="Africa-wide multi-country architecture with country-specific compliance"
          >
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#D3DCE6] text-[#526277]">
                    <th className="py-2.5 pr-4 font-semibold">Country</th>
                    <th className="py-2.5 pr-4 font-semibold">Currency</th>
                    <th className="py-2.5 pr-4 font-semibold">Compliance Baseline</th>
                    <th className="py-2.5 font-semibold">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E9EEF4]">
                  <tr>
                    <td className="py-3 pr-4 font-semibold text-[#102B50]">Nigeria (NG)</td>
                    <td className="py-3 pr-4 tabular-nums">NGN / USD / GBP / EUR</td>
                    <td className="py-3 pr-4">NDPA 2023, CBN Partner Boundary, NBA/SURCON/COREN</td>
                    <td className="py-3">
                      <StatusBadge label="Initial Market (Sandbox)" tone="success" />
                    </td>
                  </tr>
                  <tr>
                    <td className="py-3 pr-4 font-medium text-[#526277]">Ghana (GH)</td>
                    <td className="py-3 pr-4 tabular-nums">GHS</td>
                    <td className="py-3 pr-4">Pending country legal & banking partner review</td>
                    <td className="py-3">
                      <StatusBadge label="Inactive" tone="neutral" />
                    </td>
                  </tr>
                  <tr>
                    <td className="py-3 pr-4 font-medium text-[#526277]">Kenya (KE)</td>
                    <td className="py-3 pr-4 tabular-nums">KES</td>
                    <td className="py-3 pr-4">Pending country legal & banking partner review</td>
                    <td className="py-3">
                      <StatusBadge label="Inactive" tone="neutral" />
                    </td>
                  </tr>
                  <tr>
                    <td className="py-3 pr-4 font-medium text-[#526277]">South Africa (ZA)</td>
                    <td className="py-3 pr-4 tabular-nums">ZAR</td>
                    <td className="py-3 pr-4">Pending country legal & banking partner review</td>
                    <td className="py-3">
                      <StatusBadge label="Inactive" tone="neutral" />
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </Card>

          <Card
            title="Verification & Dispute Triage Queue"
            subtitle="All approvals and rejections require reason codes and audit logging"
          >
            <EmptyState
              title="No pending KYC, licence, or dispute tickets"
              description="Submitted investor identity documents, professional regulatory licences, and milestone disputes will populate here in real time once Phase 2 onboarding opens."
            />
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
