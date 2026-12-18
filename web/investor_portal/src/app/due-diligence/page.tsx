"use client";

import React, { useEffect, useState } from "react";
import {
  AlertBanner,
  AppShell,
  Button,
  Card,
  EmptyState,
  ErrorState,
  EvidenceStagePill,
  LoadingSkeleton,
  RiskClassificationPill,
  SelectInput,
  StatusBadge,
} from "@dph/design-system";
import {
  createPhase3ProjectsApi,
  createPhase4ExecutionApi,
  DocumentItemDto,
  DphApiClient,
  DphApiClientError,
  ProjectSummaryItemDto,
  PropertyItemDto,
} from "@dph/api-client";

const DUE_DILIGENCE_NAV = [
  { label: "Portfolio Overview", href: "/" },
  { label: "Projects, Budgets & Contracts", href: "/projects" },
  { label: "Property Due Diligence & Vault", href: "/due-diligence", active: true },
  { label: "BOQs, Milestones & Inspections", href: "/milestones" },
  { label: "Verified Professionals", href: "/professionals" },
] as const;

export default function InvestorPropertyDueDiligencePage() {
  const [projects, setProjects] = useState<ProjectSummaryItemDto[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [properties, setProperties] = useState<PropertyItemDto[]>([]);
  const [documents, setDocuments] = useState<DocumentItemDto[]>([]);
  const [expiringUrlNote, setExpiringUrlNote] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<{ message: string; requestId?: string } | null>(null);

  function buildClient() {
    return new DphApiClient({
      baseUrl: process.env.NEXT_PUBLIC_API_BASE_URL,
      getAccessToken: () =>
        typeof window !== "undefined" ? sessionStorage.getItem("dph_access_token") : null,
    });
  }

  async function loadInitialProjects() {
    setIsLoading(true);
    setError(null);
    try {
      const client = buildClient();
      const projs = await createPhase3ProjectsApi(client).listMyProjects();
      setProjects(projs);
      if (projs[0]) {
        setSelectedProjectId(projs[0].project_id);
        await loadProjectDueDiligence(projs[0].project_id);
      }
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsLoading(false);
    }
  }

  async function loadProjectDueDiligence(projectId: string) {
    try {
      const execApi = createPhase4ExecutionApi(buildClient());
      const [props, docs] = await Promise.all([
        execApi.listProjectProperties(projectId),
        execApi.listProjectDocuments(projectId),
      ]);
      setProperties(props);
      setDocuments(docs);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  useEffect(() => {
    void loadInitialProjects();
  }, []);

  async function handleGenerateVaultLink(documentId: string) {
    setError(null);
    setExpiringUrlNote(null);
    try {
      const dl = await createPhase4ExecutionApi(buildClient()).getExpiringDownloadLink(documentId);
      setExpiringUrlNote(
        `Signed Private Vault Link Issued (Expires in ${dl.expires_in_seconds}s, access logged): ${dl.expiring_download_url}`
      );
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  async function handlePropertyDecision(
    propertyId: string,
    decision: "investor_approved" | "investor_rejected"
  ) {
    setError(null);
    try {
      await createPhase4ExecutionApi(buildClient()).decidePropertyAcquisition(
        propertyId,
        decision,
        `Recorded ${decision} after reviewing 4-tier legal, survey, and site evidence.`
      );
      if (selectedProjectId) await loadProjectDueDiligence(selectedProjectId);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  return (
    <AppShell portal="investor" navItems={DUE_DILIGENCE_NAV}>
      <div className="space-y-6">
        <AlertBanner
          tone="gold"
          title="Epistemic Honesty Rule — Four Distinct Due Diligence Stages"
          message="DPH strictly separates (1) Document Uploaded, (2) Specialist Check Requested, (3) Specialist Check Completed, and (4) Independently Confirmed. Uploading a vendor title never establishes verified ownership without qualified NBA legal & SURCON survey review."
        />

        {expiringUrlNote && (
          <AlertBanner
            tone="info"
            title="Private Document Vault — Expiring Download Token Generated"
            message={expiringUrlNote}
          />
        )}

        {error && (
          <ErrorState
            title="Due diligence workspace notice"
            message={error.message}
            requestId={error.requestId}
            onRetry={() => void loadInitialProjects()}
          />
        )}

        {projects.length > 0 && (
          <Card title="Select Active Project">
            <SelectInput
              label="Monitored Project"
              options={projects.map((p) => ({
                value: p.project_id,
                label: `${p.project_code} — ${p.title}`,
              }))}
              value={selectedProjectId}
              onChange={(e) => {
                setSelectedProjectId(e.target.value);
                void loadProjectDueDiligence(e.target.value);
              }}
            />
          </Card>
        )}

        <div className="grid gap-6 lg:grid-cols-5">
          <Card
            className="lg:col-span-3"
            title={`Candidate Properties & 4-Tier Verifications (${properties.length})`}
            subtitle="Title, Registry Search, Encumbrance, SURCON Charting & NBA Legal Opinion"
          >
            {isLoading ? (
              <LoadingSkeleton rows={3} />
            ) : properties.length === 0 ? (
              <EmptyState
                title="No candidate properties attached yet"
                description="Register a land or property parcel on an active Land Acquisition project to commission NBA legal and SURCON survey checks."
              />
            ) : (
              <div className="space-y-4">
                {properties.map((prop) => (
                  <div
                    key={prop.property_id}
                    className="rounded-[10px] border border-[#D3DCE6] p-4 space-y-3 text-xs"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <p className="font-mono text-[11px] text-[#526277]">{prop.property_code}</p>
                        <h3 className="text-sm font-semibold text-[#102B50]">{prop.title}</h3>
                        <p className="text-[#526277]">
                          {prop.city_or_locality}, {prop.state_code} • Claimed Title:{" "}
                          <strong>{prop.claimed_title_type}</strong>
                        </p>
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <RiskClassificationPill risk={prop.overall_risk_classification} />
                        <StatusBadge label={prop.acquisition_status} tone="info" />
                      </div>
                    </div>

                    <div className="space-y-2 border-t border-[#E9EEF4] pt-3">
                      <p className="font-semibold text-[#102B50]">
                        Verification Checks ({prop.verifications.length})
                      </p>
                      {prop.verifications.map((v) => (
                        <div
                          key={v.verification_id}
                          className="rounded-[8px] bg-[#F4F7FA] p-3 space-y-1.5"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-semibold text-[#253447]">
                              {v.verification_type} ({v.assigned_specialist_role})
                            </span>
                            <EvidenceStagePill stage={v.evidence_stage} />
                          </div>
                          {v.registry_or_charting_reference && (
                            <p className="font-mono text-[11px] text-[#526277]">
                              Registry / Charting Ref: {v.registry_or_charting_reference}
                            </p>
                          )}
                          {v.findings_summary && <p>{v.findings_summary}</p>}
                          {v.legal_or_technical_opinion && (
                            <p className="font-medium text-[#102B50]">
                              Opinion: {v.legal_or_technical_opinion}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>

                    {prop.acquisition_status !== "investor_approved" &&
                      prop.acquisition_status !== "investor_rejected" && (
                        <div className="flex flex-wrap gap-2 pt-2">
                          <Button
                            variant="primary"
                            onClick={() =>
                              void handlePropertyDecision(prop.property_id, "investor_approved")
                            }
                          >
                            Approve Acquisition
                          </Button>
                          <Button
                            variant="danger"
                            onClick={() =>
                              void handlePropertyDecision(prop.property_id, "investor_rejected")
                            }
                          >
                            Reject Property
                          </Button>
                        </div>
                      )}
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card
            className="lg:col-span-2"
            title={`Private Document Vault (${documents.length})`}
            subtitle="Zero public URLs • Malware-scanned • 180s expiring links"
          >
            {documents.length === 0 ? (
              <EmptyState
                title="No project documents in vault"
                description="Uploaded title deeds, survey plans, BOQs, drawings, and inspection reports are stored privately here."
              />
            ) : (
              <div className="space-y-2.5 text-xs">
                {documents.map((doc) => {
                  const latest = doc.versions[doc.versions.length - 1];
                  return (
                    <div
                      key={doc.document_id}
                      className="rounded-[8px] border border-[#D3DCE6] p-3 space-y-2"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <p className="font-semibold text-[#102B50]">
                            {doc.title} (v{doc.current_version_number})
                          </p>
                          <p className="text-[#526277]">Category: {doc.category}</p>
                        </div>
                        <StatusBadge
                          label={`Scan: ${latest?.malware_scan_status ?? "pending"}`}
                          tone={latest?.malware_scan_status === "clean" ? "success" : "danger"}
                        />
                      </div>
                      <Button
                        variant="outline"
                        onClick={() => void handleGenerateVaultLink(doc.document_id)}
                      >
                        Request Expiring Download Link
                      </Button>
                    </div>
                  );
                })}
              </div>
            )}
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
