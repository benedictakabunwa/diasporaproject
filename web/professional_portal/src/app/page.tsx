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

const PROFESSIONAL_NAV = [
  { label: "Operations Workspace", href: "/", active: true },
  { label: "Invoices & Payout Status", href: "/payouts", badge: "Phase 5" },
  { label: "Execution, Milestones & Inspections", href: "/execution" },
  { label: "Messages, Alerts & Disputes", href: "/communications" },
  { label: "RFP Opportunities & Quotations", href: "/opportunities" },
  { label: "Credentials & Licences", href: "/onboarding/credentials" },
  { label: "Sign In", href: "/auth/login" },
  { label: "Register Practice", href: "/auth/register" },
] as const;

export default function ProfessionalPortalPage() {
  return (
    <AppShell
      portal="professional"
      navItems={PROFESSIONAL_NAV}
      headerActions={<Button variant="primary">Submit Licences for Review</Button>}
    >
      <div className="space-y-6">
        <AlertBanner
          tone="warning"
          title="Verification Policy: Uploading Documents Does Not Grant Automatic Verification"
          message="Your professional badge activates only after a DPH Verification Officer validates your identity, qualifications, and regulatory licence (NBA, SURCON, ARCON, COREN, NIQS, or CORBON)."
        />

        <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <KpiCard
            label="Verification Status"
            value="Pending"
            caption="Complete onboarding in Phase 2"
            badge={<StatusBadge label="Not Yet Submitted" tone="neutral" />}
          />
          <KpiCard
            label="Assigned Projects"
            value="0"
            caption="Requires Verified status to accept awards"
          />
          <KpiCard
            label="Submitted Proposals / BOQs"
            value="0"
            caption="Itemised decimal pricing enforced"
          />
          <KpiCard
            label="Inspection Queue"
            value="0"
            caption="Conflict-of-interest checks enforced"
          />
        </section>

        <div className="grid gap-6 lg:grid-cols-2">
          <Card
            title="Available Project Opportunities"
            subtitle="Matched to your verified service categories and Nigerian state coverage"
          >
            <EmptyState
              title="No opportunities unlocked yet"
              description="Complete identity verification and submit your professional licences and past project portfolio to receive diaspora project RFPs."
              action={<Button variant="outline">Prepare Credential Dossier</Button>}
            />
          </Card>

          <Card
            title="Independent Inspection & Conflict-of-Interest Rules"
            subtitle="Mandatory separation between execution and verification"
          >
            <ul className="space-y-2.5 text-xs leading-relaxed text-[#253447]">
              <li className="rounded-[8px] bg-[#F4F7FA] p-3">
                <strong>1. Strict Separation of Duties:</strong> A contractor, builder, or project
                manager performing milestone work is blocked at the API layer from inspecting or
                approving their own deliverables.
              </li>
              <li className="rounded-[8px] bg-[#F4F7FA] p-3">
                <strong>2. Geo-Tagged & Timestamped Evidence:</strong> Independent inspectors attach
                dated site photographs, videos, defect logs, and consented GPS coordinates.
              </li>
              <li className="rounded-[8px] bg-[#F4F7FA] p-3">
                <strong>3. Milestone Payout Gate:</strong> Marked completion never triggers
                automatic payout; disbursements require inspection sign-off and investor approval.
              </li>
            </ul>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
