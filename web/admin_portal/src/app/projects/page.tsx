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
  StatusBadge,
  TextareaInput,
} from "@dph/design-system";
import {
  createPhase3ProjectsApi,
  DphApiClient,
  DphApiClientError,
  ProjectCategoryItemDto,
  ProjectRequestItemDto,
  ProjectSummaryItemDto,
} from "@dph/api-client";

const ADMIN_PROJECTS_NAV = [
  { label: "Operations Command", href: "/" },
  { label: "Project Intake & Categories", href: "/projects", active: true },
  { label: "KYC & Licence Verification", href: "/verifications" },
  { label: "Officer Sign In", href: "/auth/login" },
] as const;

export default function AdminProjectOversightPage() {
  const [requests, setRequests] = useState<ProjectRequestItemDto[]>([]);
  const [projects, setProjects] = useState<ProjectSummaryItemDto[]>([]);
  const [categories, setCategories] = useState<ProjectCategoryItemDto[]>([]);
  const [reviewNotes, setReviewNotes] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<{ message: string; requestId?: string } | null>(null);

  function getApi() {
    return createPhase3ProjectsApi(
      new DphApiClient({
        baseUrl: process.env.NEXT_PUBLIC_API_BASE_URL,
        getAccessToken: () =>
          typeof window !== "undefined"
            ? sessionStorage.getItem("dph_admin_access_token")
            : null,
      })
    );
  }

  async function loadAll() {
    setIsLoading(true);
    setError(null);
    try {
      const api = getApi();
      const [cats, reqs, projs] = await Promise.all([
        api.listCategories(true),
        api.listProjectRequests(),
        api.listMyProjects(),
      ]);
      setCategories(cats);
      setRequests(reqs);
      setProjects(projs);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      } else {
        setError({
          message:
            "Sign in with an Operations Manager or Admin account to manage live project intake.",
        });
      }
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    void loadAll();
  }, []);

  async function handleApproveRequest(requestId: string) {
    setError(null);
    try {
      await getApi().reviewProjectRequest(
        requestId,
        "approve_and_open_project",
        reviewNotes.trim() || "Approved by DPH Operations and opened for verified proposals."
      );
      setReviewNotes("");
      await loadAll();
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  return (
    <AppShell
      portal="admin"
      navItems={ADMIN_PROJECTS_NAV}
      headerActions={
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => void loadAll()}>
            Refresh
          </Button>
          <Link href="/auth/login">
            <Button variant="primary">Officer Sign In</Button>
          </Link>
        </div>
      }
    >
      <div className="space-y-6">
        <AlertBanner
          tone="info"
          title="Operations Project Intake & Extensible Category Governance"
          message="Approving a Project Request initializes its unique DPH project code, baseline single-currency ProjectBudget, and opens it for Verified Professional proposals."
        />

        {error && (
          <ErrorState
            title="Operations oversight notice"
            message={error.message}
            requestId={error.requestId}
            onRetry={() => void loadAll()}
          />
        )}

        <div className="grid gap-6 lg:grid-cols-2">
          <Card
            title={`Investor Project Requests (${requests.length})`}
            subtitle="Step 2 of Project Lifecycle: Platform review & conversion"
          >
            {isLoading ? (
              <LoadingSkeleton rows={3} />
            ) : requests.length === 0 ? (
              <EmptyState
                title="No pending project requests"
                description="Submitted Diaspora Investor briefs appear here for scope validation before opening to professional bidding."
              />
            ) : (
              <div className="space-y-4">
                <TextareaInput
                  label="Operations Review Note (Recorded in Audit Log)"
                  rows={2}
                  value={reviewNotes}
                  onChange={(e) => setReviewNotes(e.target.value)}
                  placeholder="Scope & baseline budget reviewed; opening RFP to verified professionals."
                />
                {requests.map((r) => (
                  <div
                    key={r.id}
                    className="rounded-[10px] border border-[#D3DCE6] p-3.5 text-xs space-y-2"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-[#102B50]">{r.title}</span>
                      <StatusBadge
                        label={r.status}
                        tone={r.status === "converted_to_project" ? "success" : "warning"}
                      />
                    </div>
                    <p className="text-[#526277]">
                      {r.category_name} • {r.city_or_locality}, {r.state_code} • Budget:{" "}
                      <strong className="tabular-nums">
                        {r.estimated_budget_amount} {r.currency_code}
                      </strong>
                    </p>
                    {r.status === "submitted" && (
                      <Button
                        variant="primary"
                        onClick={() => void handleApproveRequest(r.id)}
                      >
                        Approve & Open RFP Project
                      </Button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </Card>

          <div className="space-y-6">
            <Card
              title={`Active Platform Projects (${projects.length})`}
              subtitle="16-status lifecycle oversight"
            >
              {projects.length === 0 ? (
                <EmptyState
                  title="No active projects yet"
                  description="Approved project requests convert into monitored projects here."
                />
              ) : (
                <div className="space-y-2.5 text-xs">
                  {projects.map((p) => (
                    <div
                      key={p.project_id}
                      className="flex items-center justify-between rounded-[8px] border border-[#D3DCE6] p-3"
                    >
                      <div>
                        <p className="font-mono text-[11px] text-[#526277]">{p.project_code}</p>
                        <p className="font-semibold text-[#102B50]">{p.title}</p>
                      </div>
                      <ProjectStatusPill status={p.status} />
                    </div>
                  ))}
                </div>
              )}
            </Card>

            <Card
              title="Extensible Project Categories Catalog"
              subtitle="Supports MVP 1, MVP 2, Post-MVP Business Establishment, and future types"
            >
              <div className="space-y-2 text-xs">
                {categories.map((cat) => (
                  <div
                    key={cat.id}
                    className="flex items-center justify-between rounded-[8px] border border-[#D3DCE6] bg-[#F4F7FA] p-2.5"
                  >
                    <div>
                      <p className="font-semibold text-[#102B50]">{cat.name}</p>
                      <p className="text-[11px] text-[#526277]">Stage: {cat.mvp_stage}</p>
                    </div>
                    <StatusBadge
                      label={cat.is_active ? "Active" : "Post-MVP (Deferred)"}
                      tone={cat.is_active ? "success" : "neutral"}
                    />
                  </div>
                ))}
              </div>
            </Card>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
