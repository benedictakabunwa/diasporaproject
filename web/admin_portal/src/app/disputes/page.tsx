"use client";

import React, { useEffect, useState } from "react";
import {
  AlertBanner,
  AppShell,
  Button,
  Card,
  DisputeSeverityPill,
  DisputeStatusPill,
  DisputeTimeline,
  EmptyState,
  ErrorState,
  KpiCard,
  LoadingSkeleton,
  SegmentedTabs,
  SelectInput,
  StatusBadge,
  TextareaInput,
  TextInput,
} from "@dph/design-system";
import {
  AnnouncementItemDto,
  AnnouncementSeverity,
  createPhase4ExecutionApi,
  createPhase6CommunicationApi,
  DISPUTE_OUTCOME_LABELS,
  DisputeItemDto,
  DisputeResolutionOutcome,
  DphApiClient,
  DphApiClientError,
} from "@dph/api-client";

const NAV_ITEMS = [
  { label: "Operations Command", href: "/" },
  { label: "Financial Reconciliation & Ledger", href: "/reconciliation" },
  { label: "Disputes & Announcements", href: "/disputes", active: true },
  { label: "Inspections & Due Diligence QA", href: "/inspections" },
  { label: "Project Intake & Categories", href: "/projects" },
  { label: "KYC & Licence Verification", href: "/verifications" },
] as const;

type TabKey = "disputes" | "announcements";

export default function AdminDisputesAndAnnouncementsPage() {
  const [tab, setTab] = useState<TabKey>("disputes");
  const [disputes, setDisputes] = useState<DisputeItemDto[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [selectedDisputeId, setSelectedDisputeId] = useState("");

  // Officer actions
  const [reviewNote, setReviewNote] = useState("");
  const [escalationReason, setEscalationReason] = useState("");
  const [escalationHold, setEscalationHold] = useState(true);
  const [outcome, setOutcome] = useState<DisputeResolutionOutcome>("compromise_settlement");
  const [resolutionSummary, setResolutionSummary] = useState("");
  const [financialNote, setFinancialNote] = useState("");
  const [releaseHold, setReleaseHold] = useState(true);

  // Announcements
  const [announcements, setAnnouncements] = useState<AnnouncementItemDto[]>([]);
  const [annTitle, setAnnTitle] = useState("");
  const [annBody, setAnnBody] = useState("");
  const [annCountry, setAnnCountry] = useState("NG");
  const [annSeverity, setAnnSeverity] = useState<AnnouncementSeverity>("info");
  const [annBroadcast, setAnnBroadcast] = useState(true);

  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<{ message: string; requestId?: string } | null>(null);
  const [successNote, setSuccessNote] = useState<string | null>(null);

  function buildClient() {
    return new DphApiClient({
      baseUrl: process.env.NEXT_PUBLIC_API_BASE_URL,
      getAccessToken: () =>
        typeof window !== "undefined" ? sessionStorage.getItem("dph_access_token") : null,
    });
  }

  async function loadAll(nextStatus = statusFilter, nextSeverity = severityFilter) {
    setIsLoading(true);
    setError(null);
    try {
      const api = createPhase6CommunicationApi(buildClient());
      const [dsps, anns] = await Promise.all([
        api.listAdminDisputes({
          status: nextStatus || undefined,
          severity: nextSeverity || undefined,
        }),
        api.listAnnouncements(),
      ]);
      setDisputes(dsps);
      if (dsps[0] && !dsps.some((d) => d.dispute_id === selectedDisputeId)) {
        setSelectedDisputeId(dsps[0].dispute_id);
      }
      setAnnouncements(anns);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    void loadAll();
  }, []);

  async function handleOfficerNote(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedDisputeId || !reviewNote.trim()) return;
    setError(null);
    setSuccessNote(null);
    setIsSubmitting(true);
    try {
      await createPhase6CommunicationApi(buildClient()).respondToDispute(
        selectedDisputeId,
        reviewNote.trim()
      );
      setReviewNote("");
      setSuccessNote("Operations review note recorded.");
      await loadAll();
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleEscalate(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedDisputeId || !escalationReason.trim()) return;
    setError(null);
    setSuccessNote(null);
    setIsSubmitting(true);
    try {
      await createPhase6CommunicationApi(buildClient()).escalateDispute(
        selectedDisputeId,
        escalationReason.trim(),
        escalationHold
      );
      setEscalationReason("");
      setSuccessNote("Dispute escalated to Compliance / Senior Operations.");
      await loadAll();
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleResolve(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedDisputeId || !resolutionSummary.trim()) return;
    setError(null);
    setSuccessNote(null);
    setIsSubmitting(true);
    try {
      await createPhase6CommunicationApi(buildClient()).resolveDispute(selectedDisputeId, {
        resolution_outcome: outcome,
        resolution_summary: resolutionSummary.trim(),
        financial_action_note: financialNote.trim() || undefined,
        release_payout_hold: releaseHold,
      });
      setResolutionSummary("");
      setFinancialNote("");
      setSuccessNote("Dispute formally resolved and audit-logged.");
      await loadAll();
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handlePublishAnnouncement(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccessNote(null);
    setIsSubmitting(true);
    try {
      await createPhase6CommunicationApi(buildClient()).publishAnnouncement({
        title: annTitle.trim(),
        body: annBody.trim(),
        target_country_iso: annCountry.trim() || undefined,
        severity: annSeverity,
        broadcast_to_users: annBroadcast,
      });
      setAnnTitle("");
      setAnnBody("");
      setSuccessNote("Announcement published.");
      await loadAll();
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleViewEvidence(documentId: string) {
    try {
      const link = await createPhase4ExecutionApi(buildClient()).getExpiringDownloadLink(documentId);
      const base = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1").replace(
        /\/api\/v1$/,
        ""
      );
      window.open(`${base}${link.expiring_download_url}`, "_blank", "noopener,noreferrer");
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  const activeDispute = disputes.find((d) => d.dispute_id === selectedDisputeId) ?? disputes[0];
  const openCount = disputes.filter((d) => d.status !== "resolved" && d.status !== "closed").length;
  const escalatedCount = disputes.filter((d) => d.status === "escalated").length;
  const holdCount = disputes.filter((d) => d.hold_project_payouts).length;

  return (
    <AppShell
      portal="admin"
      navItems={NAV_ITEMS}
      headerActions={<StatusBadge label={`${openCount} Active Disputes`} tone={openCount > 0 ? "warning" : "success"} />}
    >
      <div className="space-y-6">
        <section className="grid gap-4 sm:grid-cols-3">
          <KpiCard label="Open / Under Review" value={String(openCount)} caption="Require Operations action" />
          <KpiCard label="Escalated" value={String(escalatedCount)} caption="Compliance / Senior Ops" />
          <KpiCard label="Active Payout Holds" value={String(holdCount)} caption="Blocks milestone disbursements" />
        </section>

        {error && (
          <ErrorState
            title="Operations action error"
            message={error.message}
            requestId={error.requestId}
            onRetry={() => void loadAll()}
          />
        )}
        {successNote && <AlertBanner tone="info" title="Recorded" message={successNote} />}

        <SegmentedTabs<TabKey>
          ariaLabel="Operations sections"
          value={tab}
          onChange={setTab}
          tabs={[
            { value: "disputes", label: "Dispute Resolution Queue", count: openCount },
            { value: "announcements", label: "Platform Announcements", count: announcements.length },
          ]}
        />

        {isLoading ? (
          <Card>
            <LoadingSkeleton rows={4} />
          </Card>
        ) : tab === "disputes" ? (
          <div className="grid gap-6 lg:grid-cols-3">
            <Card title="Dispute Queue" subtitle="Filter by status or severity">
              <div className="space-y-3">
                <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-1">
                  <SelectInput
                    label="Status"
                    options={[
                      { value: "", label: "All statuses" },
                      { value: "open", label: "Open" },
                      { value: "under_review", label: "Under Review" },
                      { value: "escalated", label: "Escalated" },
                      { value: "resolved", label: "Resolved" },
                    ]}
                    value={statusFilter}
                    onChange={(e) => {
                      setStatusFilter(e.target.value);
                      void loadAll(e.target.value, severityFilter);
                    }}
                  />
                  <SelectInput
                    label="Severity"
                    options={[
                      { value: "", label: "All severities" },
                      { value: "critical", label: "Critical" },
                      { value: "high", label: "High" },
                      { value: "medium", label: "Medium" },
                      { value: "low", label: "Low" },
                    ]}
                    value={severityFilter}
                    onChange={(e) => {
                      setSeverityFilter(e.target.value);
                      void loadAll(statusFilter, e.target.value);
                    }}
                  />
                </div>

                {disputes.length === 0 ? (
                  <EmptyState title="Queue clear" description="No disputes match the current filters." />
                ) : (
                  <div className="space-y-2">
                    {disputes.map((d) => (
                      <button
                        key={d.dispute_id}
                        type="button"
                        onClick={() => setSelectedDisputeId(d.dispute_id)}
                        className={`w-full rounded-[8px] border p-3 text-left text-xs ${
                          activeDispute?.dispute_id === d.dispute_id
                            ? "border-[#102B50] bg-[#E8F0FC]/60"
                            : "border-[#D3DCE6] hover:bg-[#F4F7FA]"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono font-semibold text-[#102B50]">{d.dispute_number}</span>
                          {d.hold_project_payouts && <StatusBadge label="HOLD" tone="danger" />}
                        </div>
                        <p className="mt-1 font-medium text-[#253447]">{d.title}</p>
                        <div className="mt-1.5 flex flex-wrap gap-1.5">
                          <DisputeStatusPill status={d.status} />
                          <DisputeSeverityPill severity={d.severity} />
                        </div>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </Card>

            <Card className="lg:col-span-2" title={activeDispute ? `${activeDispute.dispute_number} — ${activeDispute.title}` : "Dispute Dossier"}>
              {!activeDispute ? (
                <EmptyState title="Select a dispute" description="Choose a case from the queue to review evidence and record resolution." />
              ) : (
                <div className="space-y-6">
                  <DisputeTimeline
                    openedAt={activeDispute.created_at}
                    description={activeDispute.description}
                    entries={activeDispute.responses}
                  />

                  {activeDispute.evidence_items.length > 0 && (
                    <div className="rounded-[8px] bg-[#F4F7FA] p-3 text-xs space-y-1">
                      <p className="font-semibold text-[#102B50]">Evidence Vault Files</p>
                      {activeDispute.evidence_items.map((ev) => (
                        <div key={ev.evidence_id} className="flex items-center justify-between gap-2">
                          <span>{ev.evidence_note}</span>
                          <button
                            type="button"
                            onClick={() => void handleViewEvidence(ev.document_id)}
                            className="font-medium text-[#1E5AA8] hover:underline"
                          >
                            Open Expiring Link
                          </button>
                        </div>
                      ))}
                    </div>
                  )}

                  {activeDispute.status !== "resolved" && activeDispute.status !== "closed" && (
                    <div className="grid gap-5 border-t border-[#E9EEF4] pt-4 lg:grid-cols-2">
                      <form onSubmit={handleOfficerNote} className="space-y-3">
                        <TextareaInput
                          label="Operations Review Note"
                          rows={3}
                          required
                          value={reviewNote}
                          onChange={(e) => setReviewNote(e.target.value)}
                        />
                        <Button type="submit" variant="outline" isLoading={isSubmitting}>
                          Record Review Note
                        </Button>
                      </form>

                      <form onSubmit={handleEscalate} className="space-y-3">
                        <TextareaInput
                          label="Escalate to Compliance"
                          rows={3}
                          required
                          minLength={10}
                          value={escalationReason}
                          onChange={(e) => setEscalationReason(e.target.value)}
                        />
                        <label className="flex items-center gap-2 text-xs">
                          <input
                            type="checkbox"
                            checked={escalationHold}
                            onChange={(e) => setEscalationHold(e.target.checked)}
                          />
                          Hold project payouts upon escalation
                        </label>
                        <Button type="submit" variant="danger" isLoading={isSubmitting}>
                          Escalate Dispute
                        </Button>
                      </form>

                      <form
                        onSubmit={handleResolve}
                        className="space-y-3 border-t border-[#E9EEF4] pt-4 lg:col-span-2"
                      >
                        <h3 className="text-sm font-semibold text-[#102B50]">Final Resolution</h3>
                        <SelectInput
                          label="Resolution Outcome"
                          options={(Object.keys(DISPUTE_OUTCOME_LABELS) as DisputeResolutionOutcome[]).map((k) => ({
                            value: k,
                            label: DISPUTE_OUTCOME_LABELS[k],
                          }))}
                          value={outcome}
                          onChange={(e) => setOutcome(e.target.value as DisputeResolutionOutcome)}
                        />
                        <TextareaInput
                          label="Resolution Summary"
                          rows={3}
                          required
                          minLength={10}
                          value={resolutionSummary}
                          onChange={(e) => setResolutionSummary(e.target.value)}
                        />
                        <TextInput
                          label="Financial Action Note (Optional)"
                          placeholder="Any partner refund/adjustment governed by contract terms"
                          value={financialNote}
                          onChange={(e) => setFinancialNote(e.target.value)}
                        />
                        <label className="flex items-center gap-2 text-xs">
                          <input
                            type="checkbox"
                            checked={releaseHold}
                            onChange={(e) => setReleaseHold(e.target.checked)}
                          />
                          Release payout hold (restores project to Active if no other holds exist)
                        </label>
                        <Button type="submit" variant="primary" isLoading={isSubmitting}>
                          Resolve & Close Dispute
                        </Button>
                      </form>
                    </div>
                  )}
                </div>
              )}
            </Card>
          </div>
        ) : (
          <div className="grid gap-6 lg:grid-cols-2">
            <Card title="Publish Scoped Announcement" subtitle="Dispatches through NotificationProviderAdapter">
              <form onSubmit={handlePublishAnnouncement} className="space-y-3.5">
                <TextInput
                  label="Headline"
                  required
                  minLength={4}
                  value={annTitle}
                  onChange={(e) => setAnnTitle(e.target.value)}
                />
                <TextareaInput
                  label="Body"
                  rows={4}
                  required
                  minLength={10}
                  value={annBody}
                  onChange={(e) => setAnnBody(e.target.value)}
                />
                <div className="grid gap-3 sm:grid-cols-2">
                  <TextInput
                    label="Target Country ISO (blank = all)"
                    maxLength={2}
                    value={annCountry}
                    onChange={(e) => setAnnCountry(e.target.value.toUpperCase())}
                  />
                  <SelectInput
                    label="Severity"
                    options={[
                      { value: "info", label: "Info" },
                      { value: "warning", label: "Warning" },
                      { value: "critical", label: "Critical" },
                    ]}
                    value={annSeverity}
                    onChange={(e) => setAnnSeverity(e.target.value as AnnouncementSeverity)}
                  />
                </div>
                <label className="flex items-center gap-2 text-xs">
                  <input
                    type="checkbox"
                    checked={annBroadcast}
                    onChange={(e) => setAnnBroadcast(e.target.checked)}
                  />
                  Broadcast to matching users' Notification Centre & email adapter
                </label>
                <Button type="submit" variant="primary" isLoading={isSubmitting}>
                  Publish Announcement
                </Button>
              </form>
            </Card>

            <Card title="Active Announcements">
              {announcements.length === 0 ? (
                <EmptyState title="None" description="Published announcements appear here." />
              ) : (
                <ul className="space-y-3 text-xs">
                  {announcements.map((a) => (
                    <li key={a.announcement_id} className="rounded-[8px] border border-[#D3DCE6] p-3">
                      <div className="flex items-center justify-between">
                        <StatusBadge
                          label={a.severity.toUpperCase()}
                          tone={a.severity === "critical" ? "danger" : a.severity === "warning" ? "warning" : "info"}
                        />
                        <span className="text-[#526277]">{a.target_country_iso ?? "All Markets"}</span>
                      </div>
                      <p className="mt-1.5 font-semibold text-[#102B50]">{a.title}</p>
                      <p className="mt-1 text-[#526277]">{a.body}</p>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        )}
      </div>
    </AppShell>
  );
}
