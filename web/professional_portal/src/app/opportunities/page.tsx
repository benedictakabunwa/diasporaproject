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
  LoadingSkeleton,
  ProjectStatusPill,
  SelectInput,
  TextareaInput,
  TextInput,
} from "@dph/design-system";
import {
  createPhase3ProjectsApi,
  DphApiClient,
  DphApiClientError,
  ProjectSummaryItemDto,
  SubmitProposalPayload,
} from "@dph/api-client";
import {
  addDecimalMoney,
  formatDecimalMoney,
  parseDecimalMoney,
  SupportedCurrencyCode,
} from "@dph/shared-utils";

const PROF_OPPORTUNITIES_NAV = [
  { label: "Operations Workspace", href: "/" },
  { label: "RFP Opportunities & Quotation Builder", href: "/opportunities", active: true },
  { label: "Credentials & Licences", href: "/onboarding/credentials" },
  { label: "Sign In", href: "/auth/login" },
] as const;

const PROPOSED_ROLES: readonly {
  value: SubmitProposalPayload["proposed_role"];
  label: string;
}[] = [
  { value: "contractor", label: "Builder / General Contractor" },
  { value: "engineer", label: "Structural / Civil / MEP Engineer" },
  { value: "architect", label: "Architect" },
  { value: "quantity_surveyor", label: "Quantity Surveyor" },
  { value: "property_lawyer", label: "Property Lawyer" },
  { value: "land_surveyor", label: "Licensed Land Surveyor" },
  { value: "project_manager", label: "Project Manager" },
  { value: "independent_inspector", label: "Independent Site Inspector" },
];

export default function ProfessionalOpportunitiesAndQuotationPage() {
  const [opportunities, setOpportunities] = useState<ProjectSummaryItemDto[]>([]);
  const [selectedProject, setSelectedProject] = useState<ProjectSummaryItemDto | null>(null);
  const [proposedRole, setProposedRole] =
    useState<SubmitProposalPayload["proposed_role"]>("contractor");
  const [executiveSummary, setExecutiveSummary] = useState("");
  const [approach, setApproach] = useState("");
  const [durationDays, setDurationDays] = useState("180");
  const [line1Desc, setLine1Desc] = useState("Substructure & Foundation Works");
  const [line1Price, setLine1Price] = useState("12500000.00");
  const [line2Desc, setLine2Desc] = useState("Superstructure & Roof Carcass");
  const [line2Price, setLine2Price] = useState("17500000.00");

  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<{ message: string; requestId?: string } | null>(null);
  const [submittedRef, setSubmittedRef] = useState<string | null>(null);

  function getApi() {
    return createPhase3ProjectsApi(
      new DphApiClient({
        baseUrl: process.env.NEXT_PUBLIC_API_BASE_URL,
        getAccessToken: () =>
          typeof window !== "undefined"
            ? sessionStorage.getItem("dph_prof_access_token")
            : null,
      })
    );
  }

  async function loadOpportunities() {
    setIsLoading(true);
    setError(null);
    try {
      const list = await getApi().listRfpOpportunities();
      setOpportunities(list);
      setSelectedProject(list[0] ?? null);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      } else {
        setError({
          message:
            "Sign in with a Verified Professional account to view open Diaspora Project RFPs.",
        });
      }
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    void loadOpportunities();
  }, []);

  const targetCurrency = (selectedProject?.currency_code ?? "NGN") as SupportedCurrencyCode;
  let computedTotalDisplay = "—";
  try {
    const m1 = parseDecimalMoney(line1Price || "0", targetCurrency);
    const m2 = parseDecimalMoney(line2Price || "0", targetCurrency);
    computedTotalDisplay = formatDecimalMoney(addDecimalMoney(m1, m2));
  } catch {
    computedTotalDisplay = "Check decimal format";
  }

  async function handleSubmitProposal(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedProject) return;
    setError(null);
    setSubmittedRef(null);
    setIsSubmitting(true);
    try {
      const res = await getApi().submitProposal(selectedProject.project_id, {
        proposed_role: proposedRole,
        executive_summary: executiveSummary,
        approach_and_deliverables: approach,
        estimated_duration_days: Number(durationDays) || 30,
        currency_code: selectedProject.currency_code,
        line_items: [
          {
            description: line1Desc,
            unit: "lot",
            quantity: "1.0000",
            unit_price: line1Price,
          },
          {
            description: line2Desc,
            unit: "lot",
            quantity: "1.0000",
            unit_price: line2Price,
          },
        ],
      });
      setSubmittedRef(res.quotation?.reference_number ?? res.proposal_id);
      setExecutiveSummary("");
      setApproach("");
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <AppShell
      portal="professional"
      navItems={PROF_OPPORTUNITIES_NAV}
      headerActions={
        <Link href="/onboarding/credentials">
          <Button variant="outline">Verification Dossier</Button>
        </Link>
      }
    >
      <div className="space-y-6">
        <AlertBanner
          tone="info"
          title="Verified Bidding & Currency-Match Gate"
          message="Only Verified Professionals can access open RFPs. Quotations are computed using fixed-point Decimal arithmetic in the project's native currency."
        />

        {submittedRef && (
          <AlertBanner
            tone="gold"
            title="Proposal & Itemised Quotation Submitted"
            message={`Quotation reference ${submittedRef} has been transmitted to the Diaspora Investor for review.`}
          />
        )}

        {error && (
          <ErrorState
            title="Opportunities feed notice"
            message={error.message}
            requestId={error.requestId}
            onRetry={() => void loadOpportunities()}
          />
        )}

        <div className="grid gap-6 lg:grid-cols-5">
          <Card
            className="lg:col-span-2"
            title={`Open Project RFPs (${opportunities.length})`}
            subtitle="Matched to your verified service country"
          >
            {isLoading ? (
              <LoadingSkeleton rows={3} />
            ) : opportunities.length === 0 ? (
              <EmptyState
                title="No open RFPs available"
                description="Approved Diaspora Project Requests awaiting proposals appear here once your professional account holds Verified status."
              />
            ) : (
              <div className="space-y-3">
                {opportunities.map((opp) => (
                  <button
                    key={opp.project_id}
                    type="button"
                    onClick={() => setSelectedProject(opp)}
                    className={`w-full rounded-[10px] border p-3.5 text-left transition-colors ${
                      selectedProject?.project_id === opp.project_id
                        ? "border-[#102B50] bg-[#E6EEF8]"
                        : "border-[#D3DCE6] hover:bg-[#F4F7FA]"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-[11px] text-[#526277]">
                        {opp.project_code}
                      </span>
                      <ProjectStatusPill status={opp.status} />
                    </div>
                    <p className="mt-1 text-sm font-semibold text-[#102B50]">{opp.title}</p>
                    <p className="mt-0.5 text-xs text-[#526277]">
                      {opp.category_name} • Currency: {opp.currency_code}
                    </p>
                  </button>
                ))}
              </div>
            )}
          </Card>

          <Card
            className="lg:col-span-3"
            title="Submit Proposal & Itemised Quotation"
            subtitle={
              selectedProject
                ? `Target Project: ${selectedProject.title} (${selectedProject.currency_code})`
                : "Select an open RFP project on the left"
            }
          >
            {!selectedProject ? (
              <EmptyState
                title="No RFP selected"
                description="Choose an open project RFP to prepare an itemised Decimal quotation."
              />
            ) : (
              <form onSubmit={handleSubmitProposal} className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <SelectInput
                    label="Proposed Execution Role"
                    options={PROPOSED_ROLES}
                    value={proposedRole}
                    onChange={(e) =>
                      setProposedRole(
                        e.target.value as SubmitProposalPayload["proposed_role"]
                      )
                    }
                  />
                  <TextInput
                    label="Estimated Duration (Days)"
                    type="number"
                    min={1}
                    required
                    value={durationDays}
                    onChange={(e) => setDurationDays(e.target.value)}
                  />
                </div>

                <TextInput
                  label="Executive Proposal Summary"
                  required
                  minLength={10}
                  value={executiveSummary}
                  onChange={(e) => setExecutiveSummary(e.target.value)}
                  placeholder="Turnkey Substructure, Superstructure & Roof Carcass Execution"
                />

                <TextareaInput
                  label="Methodology, Deliverables & Quality Assurance"
                  required
                  rows={3}
                  value={approach}
                  onChange={(e) => setApproach(e.target.value)}
                  placeholder="Detail concrete grade testing, statutory approvals, and milestone readiness..."
                />

                <div className="rounded-[10px] border border-[#D3DCE6] bg-[#F4F7FA] p-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-[#102B50]">
                      Itemised Quotation Lines ({selectedProject.currency_code})
                    </span>
                    <span className="text-sm font-semibold text-[#102B50] tabular-nums">
                      Computed Total: {computedTotalDisplay}
                    </span>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <TextInput
                      label="Line 1 Deliverable"
                      required
                      value={line1Desc}
                      onChange={(e) => setLine1Desc(e.target.value)}
                    />
                    <TextInput
                      label="Line 1 Amount (Decimal)"
                      required
                      value={line1Price}
                      onChange={(e) => setLine1Price(e.target.value)}
                    />
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <TextInput
                      label="Line 2 Deliverable"
                      required
                      value={line2Desc}
                      onChange={(e) => setLine2Desc(e.target.value)}
                    />
                    <TextInput
                      label="Line 2 Amount (Decimal)"
                      required
                      value={line2Price}
                      onChange={(e) => setLine2Price(e.target.value)}
                    />
                  </div>
                </div>

                <Button type="submit" variant="primary" isLoading={isSubmitting}>
                  Transmit Proposal & Itemised Quotation
                </Button>
              </form>
            )}
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
