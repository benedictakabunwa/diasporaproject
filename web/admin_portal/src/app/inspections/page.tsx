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
  EvidenceStagePill,
  LoadingSkeleton,
  SelectInput,
  StatusBadge,
  TextareaInput,
} from "@dph/design-system";
import {
  createPhase3ProjectsApi,
  createPhase4ExecutionApi,
  DphApiClient,
  DphApiClientError,
  InspectionItemDto,
  ProjectSummaryItemDto,
  PropertyItemDto,
} from "@dph/api-client";

const ADMIN_INSPECTIONS_NAV = [
  { label: "Operations Command", href: "/" },
  { label: "Inspections & Due Diligence QA", href: "/inspections", active: true },
  { label: "Project Intake & Categories", href: "/projects" },
  { label: "KYC & Licence Verification", href: "/verifications" },
] as const;

export default function AdminInspectionsAndDueDiligencePage() {
  const [projects, setProjects] = useState<ProjectSummaryItemDto[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [properties, setProperties] = useState<PropertyItemDto[]>([]);
  const [inspections, setInspections] = useState<InspectionItemDto[]>([]);
  const [confirmNotes, setConfirmNotes] = useState("");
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

  async function loadOverview() {
    setIsLoading(true);
    setError(null);
    try {
      const projs = await createPhase3ProjectsApi(buildClient()).listMyProjects();
      setProjects(projs);
      if (projs[0]) {
        setSelectedProjectId(projs[0].project_id);
        await loadProjectChecks(projs[0].project_id);
      }
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsLoading(false);
    }
  }

  async function loadProjectChecks(projectId: string) {
    try {
      const api = createPhase4ExecutionApi(buildClient());
      const [props, insps] = await Promise.all([
        api.listProjectProperties(projectId),
        api.listProjectInspections(projectId),
      ]);
      setProperties(props);
      setInspections(insps);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  useEffect(() => {
    void loadOverview();
  }, []);

  async function handleConfirmCheck(verificationId: string) {
    setError(null);
    try {
      await createPhase4ExecutionApi(buildClient()).officerConfirmPropertyCheck(
        verificationId,
        confirmNotes.trim() ||
          "Independently cross-checked specialist seal and registry search receipt."
      );
      setConfirmNotes("");
      if (selectedProjectId) await loadProjectChecks(selectedProjectId);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  return (
    <AppShell
      portal="admin"
      navItems={ADMIN_INSPECTIONS_NAV}
      headerActions={
        <Link href="/auth/login">
          <Button variant="primary">Officer Sign In</Button>
        </Link>
      }
    >
      <div className="space-y-6">
        <AlertBanner
          tone="info"
          title="Conflict-of-Interest & Tier-4 Independent Confirmation Governance"
          message="The API automatically blocks any contractor, engineer, or PM from inspecting a project on which they perform execution work (409 CONFLICT_OF_INTEREST_DETECTED) and records every blocked attempt in audit_logs."
        />

        {error && (
          <ErrorState
            title="Inspection oversight notice"
            message={error.message}
            requestId={error.requestId}
            onRetry={() => void loadOverview()}
          />
        )}

        {projects.length > 0 && (
          <Card title="Select Monitored Project">
            <SelectInput
              label="Platform Project"
              options={projects.map((p) => ({
                value: p.project_id,
                label: `${p.project_code} — ${p.title}`,
              }))}
              value={selectedProjectId}
              onChange={(e) => {
                setSelectedProjectId(e.target.value);
                void loadProjectChecks(e.target.value);
              }}
            />
          </Card>
        )}

        <div className="grid gap-6 lg:grid-cols-2">
          <Card
            title="Tier-4 Property Due Diligence Independent Confirmation"
            subtitle="Cross-check completed NBA Lawyer & SURCON Surveyor reports"
          >
            {isLoading ? (
              <LoadingSkeleton rows={3} />
            ) : properties.length === 0 ? (
              <EmptyState
                title="No property due diligence records on selected project"
                description="Completed specialist property checks appear here for Tier-4 Officer confirmation."
              />
            ) : (
              <div className="space-y-4 text-xs">
                <TextareaInput
                  label="Officer Independent Confirmation Note"
                  rows={2}
                  value={confirmNotes}
                  onChange={(e) => setConfirmNotes(e.target.value)}
                  placeholder="Confirmed registry search receipt number & practising seal..."
                />
                {properties.flatMap((p) =>
                  p.verifications.map((v) => (
                    <div
                      key={v.verification_id}
                      className="rounded-[8px] border border-[#D3DCE6] p-3 space-y-2"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-semibold text-[#102B50]">
                          {p.property_code} — {v.verification_type}
                        </span>
                        <EvidenceStagePill stage={v.evidence_stage} />
                      </div>
                      {v.findings_summary && <p>{v.findings_summary}</p>}
                      {v.evidence_stage === "check_completed" && (
                        <Button
                          variant="primary"
                          onClick={() => void handleConfirmCheck(v.verification_id)}
                        >
                          Mark Independently Confirmed (Tier 4)
                        </Button>
                      )}
                    </div>
                  ))
                )}
              </div>
            )}
          </Card>

          <Card
            title={`Independent Site Inspections & Defect Loops (${inspections.length})`}
            subtitle="Audit versioned inspection rounds and remediation status"
          >
            {inspections.length === 0 ? (
              <EmptyState
                title="No site inspections recorded yet"
                description="Milestone inspection assignments and reinspection rounds appear here."
              />
            ) : (
              <div className="space-y-2.5 text-xs">
                {inspections.map((insp) => (
                  <div
                    key={insp.inspection_id}
                    className="rounded-[8px] border border-[#D3DCE6] p-3 space-y-1"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-[#102B50]">
                        Round #{insp.inspection_round} — {insp.recorded_location_text}
                      </span>
                      <StatusBadge
                        label={insp.overall_outcome}
                        tone={insp.overall_outcome === "approved" ? "success" : "warning"}
                      />
                    </div>
                    <p className="text-[#526277]">
                      Findings logged: {insp.findings.length} • GPS Consented:{" "}
                      {insp.gps_consented ? "Yes" : "No"}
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
