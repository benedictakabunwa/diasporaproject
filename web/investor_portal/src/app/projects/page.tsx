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
  StatusBadge,
  TextareaInput,
  TextInput,
} from "@dph/design-system";
import {
  ContractItemDto,
  createPhase3ProjectsApi,
  DphApiClient,
  DphApiClientError,
  ProjectBudgetDto,
  ProjectProposalItemDto,
  ProjectRequestItemDto,
  ProjectSummaryItemDto,
} from "@dph/api-client";
import {
  formatDecimalMoney,
  parseDecimalMoney,
  SupportedCurrencyCode,
} from "@dph/shared-utils";

const PROJECTS_NAV = [
  { label: "Portfolio Overview", href: "/" },
  { label: "Projects, Budgets & Contracts", href: "/projects", active: true },
  { label: "Verified Professionals", href: "/professionals" },
  { label: "Identity Verification & MFA", href: "/onboarding/kyc" },
  { label: "Sign In", href: "/auth/login" },
] as const;

const MVP_CATEGORY_OPTIONS = [
  { value: "land_property_acquisition", label: "MVP 1 — Land and Property Acquisition" },
  { value: "residential_construction", label: "MVP 2 — Residential Construction" },
  { value: "commercial_construction", label: "MVP 2 — Commercial Construction & Warehousing" },
  { value: "property_renovation", label: "MVP 2 — Property Renovation & Remodelling" },
] as const;

const NIGERIA_STATES = [
  { value: "LA", label: "Lagos (LA)" },
  { value: "FC", label: "Abuja FCT (FC)" },
  { value: "RI", label: "Rivers (RI)" },
  { value: "OG", label: "Ogun (OG)" },
  { value: "OY", label: "Oyo (OY)" },
  { value: "EN", label: "Enugu (EN)" },
  { value: "AN", label: "Anambra (AN)" },
  { value: "ED", label: "Edo (ED)" },
] as const;

const CURRENCY_OPTIONS = [
  { value: "NGN", label: "Nigerian Naira (NGN)" },
  { value: "USD", label: "US Dollar (USD)" },
  { value: "GBP", label: "British Pound (GBP)" },
  { value: "EUR", label: "Euro (EUR)" },
] as const;

function safeFormatMoney(amount: string | null | undefined, currency: string): string {
  if (!amount) return "—";
  try {
    return formatDecimalMoney(
      parseDecimalMoney(amount, currency as SupportedCurrencyCode)
    );
  } catch {
    return `${amount} ${currency}`;
  }
}

export default function InvestorProjectsWorkspacePage() {
  const [categorySlug, setCategorySlug] = useState("residential_construction");
  const [stateCode, setStateCode] = useState("LA");
  const [city, setCity] = useState("");
  const [title, setTitle] = useState("");
  const [scopeSummary, setScopeSummary] = useState("");
  const [budgetAmount, setBudgetAmount] = useState("45000000.00");
  const [currency, setCurrency] = useState("NGN");

  const [requests, setRequests] = useState<ProjectRequestItemDto[]>([]);
  const [projects, setProjects] = useState<ProjectSummaryItemDto[]>([]);
  const [selectedProject, setSelectedProject] = useState<ProjectSummaryItemDto | null>(null);
  const [proposals, setProposals] = useState<ProjectProposalItemDto[]>([]);
  const [budget, setBudget] = useState<ProjectBudgetDto | null>(null);
  const [contracts, setContracts] = useState<ContractItemDto[]>([]);

  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<{ message: string; requestId?: string } | null>(null);
  const [successNote, setSuccessNote] = useState<string | null>(null);

  function getApi() {
    return createPhase3ProjectsApi(
      new DphApiClient({
        baseUrl: process.env.NEXT_PUBLIC_API_BASE_URL,
        getAccessToken: () =>
          typeof window !== "undefined" ? sessionStorage.getItem("dph_access_token") : null,
      })
    );
  }

  async function loadPortfolio() {
    setIsLoading(true);
    setError(null);
    try {
      const api = getApi();
      const [reqs, projs] = await Promise.all([
        api.listProjectRequests(),
        api.listMyProjects(),
      ]);
      setRequests(reqs);
      setProjects(projs);
      if (projs[0]) {
        await inspectProject(projs[0]);
      }
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsLoading(false);
    }
  }

  async function inspectProject(proj: ProjectSummaryItemDto) {
    setSelectedProject(proj);
    try {
      const api = getApi();
      const [props, bdg, ctrs] = await Promise.all([
        api.listProjectProposals(proj.project_id),
        api.getProjectBudget(proj.project_id),
        api.listProjectContracts(proj.project_id),
      ]);
      setProposals(props);
      setBudget(bdg);
      setContracts(ctrs);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  useEffect(() => {
    void loadPortfolio();
  }, []);

  async function handleSubmitRequest(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccessNote(null);
    setIsSubmitting(true);
    try {
      const created = await getApi().createProjectRequest({
        category_slug: categorySlug,
        country_iso: "NG",
        state_code: stateCode,
        city_or_locality: city,
        title,
        scope_summary: scopeSummary,
        estimated_budget_amount: budgetAmount,
        currency_code: currency,
      });
      setRequests((prev) => [created, ...prev]);
      setTitle("");
      setCity("");
      setScopeSummary("");
      setSuccessNote(
        `Project Request "${created.title}" submitted (${safeFormatMoney(
          created.estimated_budget_amount,
          created.currency_code
        )}) and queued for Operations review.`
      );
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      } else {
        setError({ message: "Sign in as an Investor to submit a Project Request." });
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleAcceptProposal(proposalId: string) {
    if (!selectedProject) return;
    setError(null);
    try {
      await getApi().decideProposal(
        selectedProject.project_id,
        proposalId,
        "accepted",
        "Approved itemised quotation via Investor Web Portal."
      );
      await inspectProject(selectedProject);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  async function handleApproveContract(contractId: string) {
    if (!selectedProject) return;
    setError(null);
    try {
      await getApi().investorApproveContract(contractId);
      await inspectProject(selectedProject);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  return (
    <AppShell
      portal="investor"
      navItems={PROJECTS_NAV}
      headerActions={
        <Link href="/professionals">
          <Button variant="outline">Browse Verified Professionals</Button>
        </Link>
      }
    >
      <div className="space-y-6">
        {successNote && (
          <AlertBanner
            tone="info"
            title="Project Request Recorded"
            message={successNote}
          />
        )}

        {error && (
          <ErrorState
            title="Project workspace notice"
            message={error.message}
            requestId={error.requestId}
            onRetry={() => void loadPortfolio()}
          />
        )}

        <div className="grid gap-6 lg:grid-cols-5">
          <Card
            className="lg:col-span-2"
            title="Initiate Diaspora Project Request"
            subtitle="Nigeria initial market • Single-currency exact Decimal budget"
          >
            <form onSubmit={handleSubmitRequest} className="space-y-3.5">
              <SelectInput
                label="Project Category"
                options={MVP_CATEGORY_OPTIONS}
                value={categorySlug}
                onChange={(e) => setCategorySlug(e.target.value)}
              />
              <div className="grid gap-3 sm:grid-cols-2">
                <SelectInput
                  label="Nigerian State"
                  options={NIGERIA_STATES}
                  value={stateCode}
                  onChange={(e) => setStateCode(e.target.value)}
                />
                <TextInput
                  label="City / Locality"
                  required
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  placeholder="Lekki Phase 2"
                />
              </div>
              <TextInput
                label="Project Title"
                required
                minLength={5}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="4-Bedroom Detached Duplex with BQ"
              />
              <div className="grid gap-3 sm:grid-cols-2">
                <TextInput
                  label="Estimated Budget (Decimal)"
                  required
                  value={budgetAmount}
                  onChange={(e) => setBudgetAmount(e.target.value)}
                  placeholder="45000000.00"
                />
                <SelectInput
                  label="Project Currency"
                  options={CURRENCY_OPTIONS}
                  value={currency}
                  onChange={(e) => setCurrency(e.target.value)}
                />
              </div>
              <TextareaInput
                label="Scope & Deliverables Brief"
                required
                rows={3}
                value={scopeSummary}
                onChange={(e) => setScopeSummary(e.target.value)}
                placeholder="Specify land size, title due diligence expectations, or construction stages..."
              />
              <Button type="submit" variant="primary" isLoading={isSubmitting} className="w-full">
                Submit Project Request
              </Button>
            </form>
          </Card>

          <div className="space-y-6 lg:col-span-3">
            <Card
              title="Active Projects & Submitted Requests"
              subtitle="Select an active project to inspect quotations, budget commitments, and versioned contracts"
            >
              {isLoading ? (
                <LoadingSkeleton rows={3} />
              ) : projects.length === 0 && requests.length === 0 ? (
                <EmptyState
                  title="No project requests or active workspaces yet"
                  description="Submit a Land Acquisition or Residential Construction brief on the left to initiate structured execution."
                />
              ) : (
                <div className="space-y-3">
                  {projects.map((p) => (
                    <button
                      key={p.project_id}
                      type="button"
                      onClick={() => void inspectProject(p)}
                      className={`flex w-full flex-wrap items-center justify-between gap-3 rounded-[10px] border p-3.5 text-left transition-colors ${
                        selectedProject?.project_id === p.project_id
                          ? "border-[#102B50] bg-[#E6EEF8]"
                          : "border-[#D3DCE6] hover:bg-[#F4F7FA]"
                      }`}
                    >
                      <div>
                        <p className="text-xs font-mono text-[#526277]">{p.project_code}</p>
                        <p className="text-sm font-semibold text-[#102B50]">{p.title}</p>
                        <p className="text-xs text-[#526277]">
                          {p.category_name} • Baseline:{" "}
                          <span className="tabular-nums font-medium">
                            {safeFormatMoney(p.baseline_budget_amount, p.currency_code)}
                          </span>
                        </p>
                      </div>
                      <ProjectStatusPill status={p.status} />
                    </button>
                  ))}

                  {requests.map((r) => (
                    <div
                      key={r.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-[10px] border border-dashed border-[#D3DCE6] bg-[#F4F7FA] p-3 text-xs"
                    >
                      <div>
                        <span className="font-semibold text-[#253447]">{r.title}</span>{" "}
                        <span className="text-[#526277]">
                          ({r.city_or_locality}, {r.state_code}) —{" "}
                          <span className="tabular-nums">
                            {safeFormatMoney(r.estimated_budget_amount, r.currency_code)}
                          </span>
                        </span>
                      </div>
                      <StatusBadge label={`Request: ${r.status}`} tone="info" />
                    </div>
                  ))}
                </div>
              )}
            </Card>

            {selectedProject && (
              <Card
                title={`Workspace: ${selectedProject.title}`}
                subtitle={`${selectedProject.project_code} • Proposals, Budget Envelope & Versioned Contracts`}
                action={<ProjectStatusPill status={selectedProject.status} />}
              >
                <div className="space-y-5 text-xs">
                  {budget && (
                    <div className="grid gap-3 rounded-[10px] border border-[#D3DCE6] bg-[#F4F7FA] p-3.5 sm:grid-cols-3">
                      <div>
                        <p className="text-[#526277]">Baseline Ceiling</p>
                        <p className="mt-0.5 text-sm font-semibold text-[#102B50] tabular-nums">
                          {safeFormatMoney(budget.baseline_ceiling_amount, budget.currency_code)}
                        </p>
                      </div>
                      <div>
                        <p className="text-[#526277]">Committed Proposals</p>
                        <p className="mt-0.5 text-sm font-semibold text-[#102B50] tabular-nums">
                          {safeFormatMoney(budget.total_committed_amount, budget.currency_code)}
                        </p>
                      </div>
                      <div>
                        <p className="text-[#526277]">Uncommitted Headroom</p>
                        <p className="mt-0.5 text-sm font-semibold text-[#1F7A5C] tabular-nums">
                          {safeFormatMoney(
                            budget.remaining_uncommitted_ceiling,
                            budget.currency_code
                          )}
                        </p>
                      </div>
                    </div>
                  )}

                  <div>
                    <h3 className="mb-2 font-semibold text-[#102B50]">
                      Submitted Proposals & Itemised Quotations ({proposals.length})
                    </h3>
                    {proposals.length === 0 ? (
                      <p className="text-[#526277]">
                        Awaiting bids from Verified Professionals matching this category.
                      </p>
                    ) : (
                      <div className="space-y-2.5">
                        {proposals.map((pr) => (
                          <div
                            key={pr.proposal_id}
                            className="rounded-[8px] border border-[#D3DCE6] p-3"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-semibold text-[#253447]">
                                {pr.executive_summary} ({pr.proposed_role})
                              </span>
                              <span className="font-semibold text-[#102B50] tabular-nums">
                                {safeFormatMoney(pr.total_quoted_amount, pr.currency_code)}
                              </span>
                            </div>
                            <div className="mt-2 flex items-center justify-between">
                              <StatusBadge
                                label={pr.status}
                                tone={pr.status === "accepted" ? "success" : "info"}
                              />
                              {pr.status === "submitted" && (
                                <Button
                                  variant="gold"
                                  onClick={() => void handleAcceptProposal(pr.proposal_id)}
                                >
                                  Accept Quotation & Assign
                                </Button>
                              )}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  <div>
                    <h3 className="mb-2 font-semibold text-[#102B50]">
                      Versioned Contracts ({contracts.length})
                    </h3>
                    {contracts.length === 0 ? (
                      <p className="text-[#526277]">
                        Contracts are prepared once you select a preferred professional proposal.
                      </p>
                    ) : (
                      <div className="space-y-2.5">
                        {contracts.map((c) => (
                          <div
                            key={c.contract_id}
                            className="flex flex-wrap items-center justify-between gap-3 rounded-[8px] border border-[#D3DCE6] p-3"
                          >
                            <div>
                              <p className="font-semibold text-[#102B50]">
                                {c.title} (v{c.current_version_number})
                              </p>
                              <p className="text-[#526277] tabular-nums">
                                {c.contract_number} •{" "}
                                {safeFormatMoney(c.contract_value, c.currency_code)}
                              </p>
                            </div>
                            <div className="flex items-center gap-2">
                              <StatusBadge
                                label={c.status}
                                tone={c.status === "executed" ? "success" : "warning"}
                              />
                              {c.status === "awaiting_investor_approval" && (
                                <Button
                                  variant="primary"
                                  onClick={() => void handleApproveContract(c.contract_id)}
                                >
                                  Approve & Execute
                                </Button>
                              )}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              </Card>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
