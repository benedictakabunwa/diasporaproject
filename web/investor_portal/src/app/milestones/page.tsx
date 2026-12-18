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
  MilestoneStatusPill,
  SelectInput,
  StatusBadge,
} from "@dph/design-system";
import {
  BoqItemDto,
  createPhase3ProjectsApi,
  createPhase4ExecutionApi,
  DphApiClient,
  DphApiClientError,
  InspectionItemDto,
  MilestoneItemDto,
  ProgressUpdateItemDto,
  ProjectSummaryItemDto,
} from "@dph/api-client";
import {
  formatDecimalMoney,
  parseDecimalMoney,
  SupportedCurrencyCode,
} from "@dph/shared-utils";

const MILESTONES_NAV = [
  { label: "Portfolio Overview", href: "/" },
  { label: "Projects, Budgets & Contracts", href: "/projects" },
  { label: "Property Due Diligence & Vault", href: "/due-diligence" },
  { label: "BOQs, Milestones & Inspections", href: "/milestones", active: true },
  { label: "Verified Professionals", href: "/professionals" },
] as const;

function fmtMoney(amount: string, currency: string): string {
  try {
    return formatDecimalMoney(parseDecimalMoney(amount, currency as SupportedCurrencyCode));
  } catch {
    return `${amount} ${currency}`;
  }
}

export default function InvestorConstructionMilestonesPage() {
  const [projects, setProjects] = useState<ProjectSummaryItemDto[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [boqs, setBoqs] = useState<BoqItemDto[]>([]);
  const [milestones, setMilestones] = useState<MilestoneItemDto[]>([]);
  const [inspections, setInspections] = useState<InspectionItemDto[]>([]);
  const [progress, setProgress] = useState<ProgressUpdateItemDto[]>([]);
  const [isLoading, setIsLoading] = useState(true);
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
        await loadExecutionData(projs[0].project_id);
      }
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsLoading(false);
    }
  }

  async function loadExecutionData(projectId: string) {
    try {
      const api = createPhase4ExecutionApi(buildClient());
      const [b, m, i, p] = await Promise.all([
        api.listProjectBoqs(projectId),
        api.listProjectMilestones(projectId),
        api.listProjectInspections(projectId),
        api.listProgressUpdates(projectId),
      ]);
      setBoqs(b);
      setMilestones(m);
      setInspections(i);
      setProgress(p);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  useEffect(() => {
    void loadInitial();
  }, []);

  async function handleApproveBoq(boqId: string) {
    setError(null);
    try {
      await createPhase4ExecutionApi(buildClient()).approveBoq(boqId);
      if (selectedProjectId) await loadExecutionData(selectedProjectId);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  async function handleApproveMilestone(milestoneId: string) {
    setError(null);
    try {
      await createPhase4ExecutionApi(buildClient()).investorApproveMilestone(
        milestoneId,
        "Approved following review of independent inspection findings."
      );
      if (selectedProjectId) await loadExecutionData(selectedProjectId);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  return (
    <AppShell portal="investor" navItems={MILESTONES_NAV}>
      <div className="space-y-6">
        <AlertBanner
          tone="gold"
          title="Milestone Verification Gate — No Automatic Disbursements"
          message="Contractors marking work complete never triggers payout. An unconflicted Independent Inspector must inspect the site and approve quality before you can authorize the milestone."
        />

        {error && (
          <ErrorState
            title="Construction execution notice"
            message={error.message}
            requestId={error.requestId}
            onRetry={() => void loadInitial()}
          />
        )}

        {projects.length > 0 && (
          <Card title="Select Active Construction Project">
            <SelectInput
              label="Project Workspace"
              options={projects.map((p) => ({
                value: p.project_id,
                label: `${p.project_code} — ${p.title}`,
              }))}
              value={selectedProjectId}
              onChange={(e) => {
                setSelectedProjectId(e.target.value);
                void loadExecutionData(e.target.value);
              }}
            />
          </Card>
        )}

        <div className="grid gap-6 lg:grid-cols-2">
          <Card
            title={`Project Milestones (${milestones.length})`}
            subtitle="Sequential deliverables & Independent Inspection approval gate"
          >
            {isLoading ? (
              <LoadingSkeleton rows={3} />
            ) : milestones.length === 0 ? (
              <EmptyState
                title="No milestones scheduled yet"
                description="Milestones break your construction budget into independently inspected deliverables."
              />
            ) : (
              <div className="space-y-3 text-xs">
                {milestones.map((ms) => (
                  <div
                    key={ms.milestone_id}
                    className="rounded-[10px] border border-[#D3DCE6] p-3.5 space-y-2"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-[#102B50]">
                        #{ms.sequence_number}. {ms.title}
                      </span>
                      <span className="font-semibold text-[#102B50] tabular-nums">
                        {fmtMoney(ms.allocated_amount, ms.currency_code)}
                      </span>
                    </div>
                    <p className="text-[#526277]">{ms.description}</p>
                    <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                      <MilestoneStatusPill status={ms.status} />
                      {ms.status === "inspection_approved" && (
                        <Button
                          variant="gold"
                          onClick={() => void handleApproveMilestone(ms.milestone_id)}
                        >
                          Approve Inspected Milestone
                        </Button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card
            title={`Independent Site Inspections & Defects (${inspections.length})`}
            subtitle="Conflict-of-interest checked • Versioned reinspection rounds"
          >
            {inspections.length === 0 ? (
              <EmptyState
                title="No inspection reports yet"
                description="Geo-tagged independent inspection reports and defect logs appear here when milestones reach site review."
              />
            ) : (
              <div className="space-y-3 text-xs">
                {inspections.map((insp) => (
                  <div
                    key={insp.inspection_id}
                    className="rounded-[10px] border border-[#D3DCE6] p-3.5 space-y-2"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-[#102B50]">
                        Inspection Round #{insp.inspection_round} — {insp.recorded_location_text}
                      </span>
                      <StatusBadge
                        label={insp.overall_outcome}
                        tone={insp.overall_outcome === "approved" ? "success" : "warning"}
                      />
                    </div>
                    {insp.executive_summary && <p>{insp.executive_summary}</p>}
                    {insp.gps_consented && insp.gps_latitude && (
                      <p className="font-mono text-[11px] text-[#526277]">
                        Consented GPS: {insp.gps_latitude}, {insp.gps_longitude}
                      </p>
                    )}
                    {insp.findings.length > 0 && (
                      <div className="space-y-1 border-t border-[#E9EEF4] pt-2">
                        {insp.findings.map((f) => (
                          <p key={f.finding_id} className="text-[#253447]">
                            • <strong>[{f.severity}] {f.item_category}:</strong>{" "}
                            {f.defect_description} ({f.is_resolved ? "Resolved" : "Open"})
                          </p>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <Card
            title={`Bills of Quantities (${boqs.length})`}
            subtitle="Exact Decimal trade breakdowns & material specifications"
          >
            {boqs.length === 0 ? (
              <EmptyState
                title="No Bills of Quantities uploaded"
                description="Itemised NIQS/Contractor BOQs appear here for line-by-line cost review."
              />
            ) : (
              <div className="space-y-3 text-xs">
                {boqs.map((b) => (
                  <div
                    key={b.boq_id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-[10px] border border-[#D3DCE6] p-3.5"
                  >
                    <div>
                      <p className="font-mono text-[11px] text-[#526277]">{b.reference_number}</p>
                      <p className="text-sm font-semibold text-[#102B50]">{b.title}</p>
                      <p className="tabular-nums text-[#526277]">
                        Total: <strong>{fmtMoney(b.total_amount, b.currency_code)}</strong>
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge
                        label={b.status}
                        tone={b.status === "investor_approved" ? "success" : "info"}
                      />
                      {b.status === "submitted" && (
                        <Button variant="primary" onClick={() => void handleApproveBoq(b.boq_id)}>
                          Approve BOQ
                        </Button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card
            title={`Site Progress Timeline (${progress.length})`}
            subtitle="Chronological field updates & media evidence"
          >
            {progress.length === 0 ? (
              <EmptyState
                title="No progress reports posted yet"
                description="Regular site narratives, completion percentages, and private vault media updates appear here."
              />
            ) : (
              <div className="space-y-2.5 text-xs">
                {progress.map((u) => (
                  <div key={u.update_id} className="rounded-[8px] border border-[#D3DCE6] p-3">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-[#102B50]">{u.headline}</span>
                      <StatusBadge label={`${u.progress_percentage}%`} tone="info" />
                    </div>
                    <p className="mt-1 text-[#526277]">{u.narrative_report}</p>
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
