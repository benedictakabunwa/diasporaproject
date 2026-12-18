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
  TextareaInput,
  TextInput,
} from "@dph/design-system";
import {
  createPhase3ProjectsApi,
  createPhase4ExecutionApi,
  DphApiClient,
  DphApiClientError,
  InspectionItemDto,
  MilestoneItemDto,
  ProjectSummaryItemDto,
} from "@dph/api-client";

const PROF_EXECUTION_NAV = [
  { label: "Operations Workspace", href: "/" },
  { label: "Execution, Milestones & Inspections", href: "/execution", active: true },
  { label: "RFP Opportunities & Quotations", href: "/opportunities" },
  { label: "Credentials & Licences", href: "/onboarding/credentials" },
] as const;

export default function ProfessionalExecutionAndInspectionPage() {
  const [projects, setProjects] = useState<ProjectSummaryItemDto[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [milestones, setMilestones] = useState<MilestoneItemDto[]>([]);
  const [inspections, setInspections] = useState<InspectionItemDto[]>([]);

  const [progressHeadline, setProgressHeadline] = useState("");
  const [progressPct, setProgressPct] = useState("50");
  const [progressNarrative, setProgressNarrative] = useState("");
  const [completionNotes, setCompletionNotes] = useState("");

  const [inspOutcome, setInspOutcome] = useState<
    "approved" | "rejected_corrections_required" | "reinspection_required"
  >("approved");
  const [inspSummary, setInspSummary] = useState("");
  const [gpsConsented, setGpsConsented] = useState(false);
  const [gpsLat, setGpsLat] = useState("");
  const [gpsLng, setGpsLng] = useState("");

  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<{ message: string; requestId?: string } | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  function buildClient() {
    return new DphApiClient({
      baseUrl: process.env.NEXT_PUBLIC_API_BASE_URL,
      getAccessToken: () =>
        typeof window !== "undefined"
          ? sessionStorage.getItem("dph_prof_access_token")
          : null,
    });
  }

  async function loadAssignedProjects() {
    setIsLoading(true);
    setError(null);
    try {
      const projs = await createPhase3ProjectsApi(buildClient()).listMyProjects();
      setProjects(projs);
      if (projs[0]) {
        setSelectedProjectId(projs[0].project_id);
        await loadProjectItems(projs[0].project_id);
      }
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsLoading(false);
    }
  }

  async function loadProjectItems(projectId: string) {
    try {
      const api = createPhase4ExecutionApi(buildClient());
      const [m, i] = await Promise.all([
        api.listProjectMilestones(projectId),
        api.listProjectInspections(projectId),
      ]);
      setMilestones(m);
      setInspections(i);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  useEffect(() => {
    void loadAssignedProjects();
  }, []);

  async function handlePostProgress(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedProjectId) return;
    setError(null);
    setNotice(null);
    try {
      await createPhase4ExecutionApi(buildClient()).postProgressUpdate(selectedProjectId, {
        headline: progressHeadline,
        progress_percentage: Number(progressPct) || 0,
        narrative_report: progressNarrative,
      });
      setProgressHeadline("");
      setProgressNarrative("");
      setNotice("Site progress report published to the Diaspora Investor timeline.");
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  async function handleSubmitMilestone(milestoneId: string) {
    setError(null);
    setNotice(null);
    try {
      await createPhase4ExecutionApi(buildClient()).submitMilestoneWork(
        milestoneId,
        completionNotes.trim() || "Work stage completed; requesting independent site inspection."
      );
      setCompletionNotes("");
      setNotice("Milestone marked work_submitted; awaiting Independent Inspector sign-off.");
      if (selectedProjectId) await loadProjectItems(selectedProjectId);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  async function handleSubmitInspection(inspectionId: string) {
    setError(null);
    setNotice(null);
    try {
      await createPhase4ExecutionApi(buildClient()).submitInspectionReport(inspectionId, {
        overall_outcome: inspOutcome,
        executive_summary: inspSummary,
        gps_consented: gpsConsented,
        gps_latitude: gpsConsented ? gpsLat || undefined : undefined,
        gps_longitude: gpsConsented ? gpsLng || undefined : undefined,
      });
      setInspSummary("");
      setNotice("Independent inspection report recorded and audited.");
      if (selectedProjectId) await loadProjectItems(selectedProjectId);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  return (
    <AppShell portal="professional" navItems={PROF_EXECUTION_NAV}>
      <div className="space-y-6">
        <AlertBanner
          tone="warning"
          title="Conflict-of-Interest & NDPA 2023 GPS Consent Rules"
          message="Execution contractors cannot inspect their own milestones. Independent Inspectors record GPS coordinates only when explicit on-site consent is checked."
        />

        {notice && <AlertBanner tone="info" title="Update Recorded" message={notice} />}

        {error && (
          <ErrorState
            title="Execution workspace notice"
            message={error.message}
            requestId={error.requestId}
            onRetry={() => void loadAssignedProjects()}
          />
        )}

        {projects.length > 0 && (
          <Card title="Assigned Project">
            <SelectInput
              label="Active Project Assignment"
              options={projects.map((p) => ({
                value: p.project_id,
                label: `${p.project_code} — ${p.title}`,
              }))}
              value={selectedProjectId}
              onChange={(e) => {
                setSelectedProjectId(e.target.value);
                void loadProjectItems(e.target.value);
              }}
            />
          </Card>
        )}

        <div className="grid gap-6 lg:grid-cols-2">
          <Card
            title="Publish Site Progress & Submit Milestones"
            subtitle="For assigned Contractors, Engineers & Project Managers"
          >
            {isLoading ? (
              <LoadingSkeleton rows={3} />
            ) : !selectedProjectId ? (
              <EmptyState
                title="No assigned projects yet"
                description="Once an Investor accepts your proposal, you can submit progress reports and milestone completion requests here."
              />
            ) : (
              <div className="space-y-5">
                <form onSubmit={handlePostProgress} className="space-y-3">
                  <div className="grid gap-3 sm:grid-cols-3">
                    <div className="sm:col-span-2">
                      <TextInput
                        label="Progress Update Headline"
                        required
                        value={progressHeadline}
                        onChange={(e) => setProgressHeadline(e.target.value)}
                        placeholder="First-floor slab formwork & reinforcement completed"
                      />
                    </div>
                    <TextInput
                      label="Completion %"
                      type="number"
                      min={0}
                      max={100}
                      required
                      value={progressPct}
                      onChange={(e) => setProgressPct(e.target.value)}
                    />
                  </div>
                  <TextareaInput
                    label="Field Narrative"
                    required
                    rows={2}
                    value={progressNarrative}
                    onChange={(e) => setProgressNarrative(e.target.value)}
                  />
                  <Button type="submit" variant="outline">
                    Post Progress Report
                  </Button>
                </form>

                <div className="border-t border-[#E9EEF4] pt-4 space-y-3 text-xs">
                  <p className="font-semibold text-[#102B50]">
                    Project Milestones ({milestones.length})
                  </p>
                  <TextInput
                    label="Milestone Completion Evidence Note"
                    value={completionNotes}
                    onChange={(e) => setCompletionNotes(e.target.value)}
                    placeholder="7-day curing complete; cube test report uploaded to Private Vault."
                  />
                  {milestones.map((ms) => (
                    <div
                      key={ms.milestone_id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-[8px] border border-[#D3DCE6] p-3"
                    >
                      <div>
                        <p className="font-semibold text-[#102B50]">
                          #{ms.sequence_number} {ms.title}
                        </p>
                        <MilestoneStatusPill status={ms.status} />
                      </div>
                      {(ms.status === "planned" ||
                        ms.status === "in_progress" ||
                        ms.status === "inspected_defects_noted") && (
                        <Button
                          variant="primary"
                          onClick={() => void handleSubmitMilestone(ms.milestone_id)}
                        >
                          Submit Work Complete
                        </Button>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </Card>

          <Card
            title={`Independent Inspection Queue (${inspections.length})`}
            subtitle="For unconflicted Verified Independent Inspectors only"
          >
            {inspections.length === 0 ? (
              <EmptyState
                title="No scheduled site inspections"
                description="Assigned conflict-free physical inspection rounds appear here for report entry."
              />
            ) : (
              <div className="space-y-4 text-xs">
                <SelectInput
                  label="Inspection Outcome"
                  options={[
                    { value: "approved", label: "Approved — Quality Confirmed" },
                    {
                      value: "reinspection_required",
                      label: "Reinspection Required — Defects Logged",
                    },
                    {
                      value: "rejected_corrections_required",
                      label: "Rejected — Major Remediation Required",
                    },
                  ]}
                  value={inspOutcome}
                  onChange={(e) =>
                    setInspOutcome(
                      e.target.value as
                        | "approved"
                        | "rejected_corrections_required"
                        | "reinspection_required"
                    )
                  }
                />
                <TextareaInput
                  label="Independent Executive Findings"
                  rows={2}
                  value={inspSummary}
                  onChange={(e) => setInspSummary(e.target.value)}
                  placeholder="Record concrete rebound hammer readings, alignment checks, and site verification..."
                />
                <label className="flex items-center gap-2 font-medium text-[#253447]">
                  <input
                    type="checkbox"
                    checked={gpsConsented}
                    onChange={(e) => setGpsConsented(e.target.checked)}
                  />
                  <span>Explicit NDPA 2023 Consent Granted to Record Site GPS Coordinates</span>
                </label>
                {gpsConsented && (
                  <div className="grid gap-3 sm:grid-cols-2">
                    <TextInput
                      label="GPS Latitude"
                      value={gpsLat}
                      onChange={(e) => setGpsLat(e.target.value)}
                      placeholder="6.447400"
                    />
                    <TextInput
                      label="GPS Longitude"
                      value={gpsLng}
                      onChange={(e) => setGpsLng(e.target.value)}
                      placeholder="3.472300"
                    />
                  </div>
                )}

                {inspections.map((insp) => (
                  <div
                    key={insp.inspection_id}
                    className="flex items-center justify-between rounded-[8px] border border-[#D3DCE6] p-3"
                  >
                    <span>
                      Round #{insp.inspection_round} — {insp.recorded_location_text} (
                      {insp.overall_outcome})
                    </span>
                    {insp.overall_outcome === "scheduled" && (
                      <Button
                        variant="primary"
                        onClick={() => void handleSubmitInspection(insp.inspection_id)}
                      >
                        Submit Report
                      </Button>
                    )}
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
