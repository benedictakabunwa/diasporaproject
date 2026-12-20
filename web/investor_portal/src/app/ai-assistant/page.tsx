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
  SelectInput,
  StatusBadge,
  TextareaInput,
  TextInput,
} from "@dph/design-system";
import {
  AiCostAnalysisDto,
  AiDocumentExtractionDto,
  AiProgressSummaryDto,
  AiRequestClassificationDto,
  createPhase3ProjectsApi,
  createPhase4ExecutionApi,
  createPhase7AiApi,
  DocumentItemDto,
  DphApiClient,
  DphApiClientError,
  ProjectSummaryItemDto,
} from "@dph/api-client";

const NAV_ITEMS = [
  { label: "Portfolio Overview", href: "/" },
  { label: "Projects, Budgets & Contracts", href: "/projects" },
  { label: "Budgets & Double-Entry Ledger", href: "/finances" },
  { label: "Property Due Diligence & Vault", href: "/due-diligence" },
  { label: "BOQs, Milestones & Inspections", href: "/milestones" },
  { label: "Messages, Alerts & Disputes", href: "/communications" },
  { label: "AI Advisory Assistant", href: "/ai-assistant", active: true },
  { label: "Verified Professionals", href: "/professionals" },
] as const;

export default function InvestorAiAssistantPage() {
  const [projects, setProjects] = useState<ProjectSummaryItemDto[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [vaultDocs, setVaultDocs] = useState<DocumentItemDto[]>([]);
  const [selectedDocId, setSelectedDocId] = useState("");

  const [progressSummary, setProgressSummary] = useState<AiProgressSummaryDto | null>(null);
  const [costAnalysis, setCostAnalysis] = useState<AiCostAnalysisDto | null>(null);
  const [docExtraction, setDocExtraction] = useState<AiDocumentExtractionDto | null>(null);
  const [classification, setClassification] = useState<AiRequestClassificationDto | null>(null);

  const [draftTitle, setDraftTitle] = useState("");
  const [draftDesc, setDraftDesc] = useState("");

  const [isLoading, setIsLoading] = useState(true);
  const [isRunning, setIsRunning] = useState(false);
  const [error, setError] = useState<{ message: string; requestId?: string } | null>(null);

  function buildClient() {
    return new DphApiClient({
      baseUrl: process.env.NEXT_PUBLIC_API_BASE_URL,
      getAccessToken: () =>
        typeof window !== "undefined" ? sessionStorage.getItem("dph_access_token") : null,
    });
  }

  async function loadProjectDocs(projectId: string) {
    const docs = await createPhase4ExecutionApi(buildClient()).listProjectDocuments(projectId);
    setVaultDocs(docs);
    setSelectedDocId(docs[0]?.document_id ?? "");
  }

  async function loadInitial() {
    setIsLoading(true);
    setError(null);
    try {
      const projs = await createPhase3ProjectsApi(buildClient()).listMyProjects();
      setProjects(projs);
      if (projs[0]) {
        setSelectedProjectId(projs[0].project_id);
        await loadProjectDocs(projs[0].project_id);
      }
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    void loadInitial();
  }, []);

  async function runAction(fn: () => Promise<void>) {
    setError(null);
    setIsRunning(true);
    try {
      await fn();
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsRunning(false);
    }
  }

  return (
    <AppShell
      portal="investor"
      navItems={NAV_ITEMS}
      headerActions={<StatusBadge label="ADVISORY ONLY — HUMAN REVIEW REQUIRED" tone="gold" />}
    >
      <div className="space-y-6">
        <AlertBanner
          tone="gold"
          title="AI Governance Guardrail: Strictly Advisory (No Autonomous Decisions)"
          message="DPH AI assists with progress summaries, delay risk indicators, Decimal cost-variance checks, and document metadata extraction. It NEVER certifies land titles, verifies licences, replaces independent inspections, or approves payments."
        />

        {error && (
          <ErrorState
            title="AI advisory notice"
            message={error.message}
            requestId={error.requestId}
            onRetry={() => void loadInitial()}
          />
        )}

        {isLoading ? (
          <Card>
            <LoadingSkeleton rows={3} />
          </Card>
        ) : (
          <>
            {projects.length > 0 && (
              <Card title="Select Project for AI Advisory Analysis">
                <SelectInput
                  label="Project"
                  options={projects.map((p) => ({
                    value: p.project_id,
                    label: `${p.project_code} — ${p.title} (${p.currency_code})`,
                  }))}
                  value={selectedProjectId}
                  onChange={(e) => {
                    setSelectedProjectId(e.target.value);
                    setProgressSummary(null);
                    setCostAnalysis(null);
                    setDocExtraction(null);
                    void loadProjectDocs(e.target.value);
                  }}
                />
              </Card>
            )}

            <div className="grid gap-6 lg:grid-cols-2">
              <Card
                title="1. Progress Summary & Delay Risk Indicators"
                subtitle="Evaluates milestones, due dates, inspection defects, and open disputes"
                action={
                  <Button
                    variant="primary"
                    disabled={!selectedProjectId}
                    isLoading={isRunning}
                    onClick={() =>
                      void runAction(async () => {
                        const res = await createPhase7AiApi(buildClient()).getProjectProgressSummary(
                          selectedProjectId
                        );
                        setProgressSummary(res);
                      })
                    }
                  >
                    Generate Summary
                  </Button>
                }
              >
                {!progressSummary ? (
                  <EmptyState
                    title="No summary generated yet"
                    description="Run the advisory summary to review real project milestones and delay indicators."
                  />
                ) : (
                  <div className="space-y-3 text-xs">
                    <div className="flex flex-wrap gap-2">
                      <StatusBadge
                        label={`Risk: ${progressSummary.delay_risk_level.replace(/_/g, " ")}`}
                        tone={
                          progressSummary.delay_risk_level === "on_track"
                            ? "success"
                            : progressSummary.delay_risk_level === "watch"
                              ? "warning"
                              : "danger"
                        }
                      />
                      {progressSummary.is_stub && <StatusBadge label="AI STUB" tone="gold" />}
                    </div>
                    <p className="text-sm text-[#253447]">{progressSummary.summary_text}</p>
                    <ul className="list-disc space-y-1 pl-4 text-[#526277]">
                      {progressSummary.risk_indicators.map((r, idx) => (
                        <li key={idx}>{r}</li>
                      ))}
                    </ul>
                    <p className="text-[11px] italic text-[#526277]">
                      {progressSummary.guardrail_disclaimer}
                    </p>
                  </div>
                )}
              </Card>

              <Card
                title="2. Quotation & BOQ Cost Variation Check"
                subtitle="Exact Decimal comparison against baseline budget and bid spread"
                action={
                  <Button
                    variant="primary"
                    disabled={!selectedProjectId}
                    isLoading={isRunning}
                    onClick={() =>
                      void runAction(async () => {
                        const res = await createPhase7AiApi(buildClient()).analyzeProjectCosts(
                          selectedProjectId
                        );
                        setCostAnalysis(res);
                      })
                    }
                  >
                    Analyze Costs
                  </Button>
                }
              >
                {!costAnalysis ? (
                  <EmptyState
                    title="No cost analysis run yet"
                    description="Compare submitted quotations and Bills of Quantities against your baseline ceiling."
                  />
                ) : (
                  <div className="space-y-3 text-xs">
                    <div className="grid grid-cols-3 gap-2 rounded-[8px] bg-[#F4F7FA] p-3 tabular-nums">
                      <div>
                        <p className="text-[#526277]">Baseline</p>
                        <p className="font-semibold text-[#102B50]">
                          {costAnalysis.baseline_budget_amount ?? "—"} {costAnalysis.currency_code}
                        </p>
                      </div>
                      <div>
                        <p className="text-[#526277]">Quoted</p>
                        <p className="font-semibold text-[#102B50]">
                          {costAnalysis.quoted_total_amount ?? "—"} {costAnalysis.currency_code}
                        </p>
                      </div>
                      <div>
                        <p className="text-[#526277]">Variance</p>
                        <p className="font-semibold text-[#102B50]">
                          {costAnalysis.variance_percentage ? `${costAnalysis.variance_percentage}%` : "—"}
                        </p>
                      </div>
                    </div>
                    <ul className="list-disc space-y-1 pl-4 text-[#253447]">
                      {costAnalysis.anomalies.map((a, idx) => (
                        <li key={idx}>{a}</li>
                      ))}
                    </ul>
                    <p className="text-[11px] italic text-[#526277]">
                      {costAnalysis.guardrail_disclaimer}
                    </p>
                  </div>
                )}
              </Card>

              <Card
                title="3. Vault Document Metadata Extraction"
                subtitle="Inspects clean Vault files only; never certifies legal title or licences"
              >
                {vaultDocs.length === 0 ? (
                  <EmptyState
                    title="No Vault documents on project"
                    description="Upload a document in Due Diligence or Milestones to extract metadata."
                  />
                ) : (
                  <div className="space-y-3 text-xs">
                    <SelectInput
                      label="Vault Document"
                      options={vaultDocs.map((d) => ({
                        value: d.document_id,
                        label: `${d.title} (${d.category})`,
                      }))}
                      value={selectedDocId}
                      onChange={(e) => setSelectedDocId(e.target.value)}
                    />
                    <Button
                      variant="outline"
                      isLoading={isRunning}
                      onClick={() =>
                        void runAction(async () => {
                          const res = await createPhase7AiApi(buildClient()).extractDocumentFields(
                            selectedProjectId,
                            selectedDocId
                          );
                          setDocExtraction(res);
                        })
                      }
                    >
                      Extract Metadata
                    </Button>
                    {docExtraction && (
                      <div className="rounded-[8px] bg-[#F4F7FA] p-3 space-y-1">
                        <pre className="overflow-x-auto text-[11px] text-[#253447]">
                          {JSON.stringify(docExtraction.extracted_fields, null, 2)}
                        </pre>
                        {docExtraction.missing_or_unverified_warnings.map((w, idx) => (
                          <p key={idx} className="text-[11px] text-[#7A4B0C]">
                            • {w}
                          </p>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </Card>

              <Card
                title="4. Project Request Classifier"
                subtitle="Suggests DPH project category and specialist disciplines before submission"
              >
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void runAction(async () => {
                      const res = await createPhase7AiApi(buildClient()).classifyProjectRequest(
                        draftTitle,
                        draftDesc
                      );
                      setClassification(res);
                    });
                  }}
                  className="space-y-3"
                >
                  <TextInput
                    label="Project Title"
                    required
                    minLength={4}
                    placeholder="e.g. Verify 2-plot C of O land title in Ajah"
                    value={draftTitle}
                    onChange={(e) => setDraftTitle(e.target.value)}
                  />
                  <TextareaInput
                    label="Project Scope"
                    rows={3}
                    required
                    minLength={10}
                    placeholder="Describe what you want to execute..."
                    value={draftDesc}
                    onChange={(e) => setDraftDesc(e.target.value)}
                  />
                  <Button type="submit" variant="primary" isLoading={isRunning}>
                    Classify Request
                  </Button>
                </form>
                {classification && (
                  <div className="mt-4 rounded-[8px] bg-[#F4F7FA] p-3 text-xs space-y-1">
                    <p className="font-semibold text-[#102B50]">
                      Suggested Category: {classification.suggested_category_slug}
                    </p>
                    <p className="text-[#253447]">
                      Specialists: {classification.suggested_specialists.join(", ")}
                    </p>
                    <p className="text-[#526277]">{classification.rationale}</p>
                  </div>
                )}
              </Card>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
