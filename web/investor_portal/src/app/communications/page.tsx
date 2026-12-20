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
  MessageThread,
  NotificationList,
  SegmentedTabs,
  SelectInput,
  StatusBadge,
  TextareaInput,
  TextInput,
} from "@dph/design-system";
import {
  AnnouncementItemDto,
  ConversationItemDto,
  createPhase2AuthApi,
  createPhase3ProjectsApi,
  createPhase4ExecutionApi,
  createPhase6CommunicationApi,
  DISPUTE_CATEGORY_LABELS,
  DisputeCategory,
  DisputeItemDto,
  DisputeSeverity,
  DocumentItemDto,
  DphApiClient,
  DphApiClientError,
  MessageItemDto,
  MilestoneItemDto,
  NotificationItemDto,
  ProjectSummaryItemDto,
} from "@dph/api-client";

const NAV_ITEMS = [
  { label: "Portfolio Overview", href: "/" },
  { label: "Projects, Budgets & Contracts", href: "/projects" },
  { label: "Budgets & Double-Entry Ledger", href: "/finances" },
  { label: "Property Due Diligence & Vault", href: "/due-diligence" },
  { label: "BOQs, Milestones & Inspections", href: "/milestones" },
  { label: "Messages, Alerts & Disputes", href: "/communications", active: true },
  { label: "Verified Professionals", href: "/professionals" },
] as const;

type TabKey = "messages" | "notifications" | "disputes";

export default function InvestorCommunicationsPage() {
  const [tab, setTab] = useState<TabKey>("messages");
  const [currentUserId, setCurrentUserId] = useState<string | null>(null);
  const [projects, setProjects] = useState<ProjectSummaryItemDto[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState("");

  // Messaging state
  const [conversations, setConversations] = useState<ConversationItemDto[]>([]);
  const [selectedConvId, setSelectedConvId] = useState("");
  const [messages, setMessages] = useState<MessageItemDto[]>([]);
  const [vaultDocs, setVaultDocs] = useState<DocumentItemDto[]>([]);
  const [newConvTitle, setNewConvTitle] = useState("");
  const [msgBody, setMsgBody] = useState("");
  const [msgAttachmentId, setMsgAttachmentId] = useState("");

  // Notifications & announcements
  const [notifications, setNotifications] = useState<NotificationItemDto[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [announcements, setAnnouncements] = useState<AnnouncementItemDto[]>([]);

  // Disputes
  const [disputes, setDisputes] = useState<DisputeItemDto[]>([]);
  const [milestones, setMilestones] = useState<MilestoneItemDto[]>([]);
  const [selectedDisputeId, setSelectedDisputeId] = useState("");
  const [disputeCategory, setDisputeCategory] = useState<DisputeCategory>("quality_defect");
  const [disputeSeverity, setDisputeSeverity] = useState<DisputeSeverity>("medium");
  const [disputeTitle, setDisputeTitle] = useState("");
  const [disputeDescription, setDisputeDescription] = useState("");
  const [disputeMilestoneId, setDisputeMilestoneId] = useState("");
  const [disputeDocId, setDisputeDocId] = useState("");
  const [holdPayouts, setHoldPayouts] = useState(false);
  const [responseBody, setResponseBody] = useState("");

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

  async function loadNotificationsAndAnnouncements() {
    const commApi = createPhase6CommunicationApi(buildClient());
    const [notifs, countRes, anns] = await Promise.all([
      commApi.listNotifications({ unreadOnly }),
      commApi.getUnreadNotificationCount(),
      commApi.listAnnouncements(),
    ]);
    setNotifications(notifs);
    setUnreadCount(countRes.unread_count);
    setAnnouncements(anns);
  }

  async function loadProjectComms(projectId: string) {
    const client = buildClient();
    const commApi = createPhase6CommunicationApi(client);
    const execApi = createPhase4ExecutionApi(client);
    const [convs, msgs, docs, dsps, ms] = await Promise.all([
      commApi.listConversations(projectId),
      commApi.listMessages(projectId),
      execApi.listProjectDocuments(projectId),
      commApi.listProjectDisputes(projectId),
      execApi.listProjectMilestones(projectId),
    ]);
    setConversations(convs);
    setSelectedConvId(convs[0]?.conversation_id ?? "");
    setMessages(msgs);
    setVaultDocs(docs);
    setDisputes(dsps);
    setSelectedDisputeId(dsps[0]?.dispute_id ?? "");
    setMilestones(ms);
  }

  async function loadInitial() {
    setIsLoading(true);
    setError(null);
    try {
      const client = buildClient();
      const [me, projs] = await Promise.all([
        createPhase2AuthApi(client).getMe(),
        createPhase3ProjectsApi(client).listMyProjects(),
      ]);
      setCurrentUserId(me.user_id);
      setProjects(projs);
      await loadNotificationsAndAnnouncements();
      const params =
        typeof window !== "undefined" ? new URLSearchParams(window.location.search) : null;
      const requestedPid = params?.get("projectId");
      const targetPid =
        (requestedPid && projs.some((p) => p.project_id === requestedPid)
          ? requestedPid
          : projs[0]?.project_id) ?? "";
      if (targetPid) {
        setSelectedProjectId(targetPid);
        await loadProjectComms(targetPid);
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

  async function handleCreateConversation(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedProjectId || !newConvTitle.trim()) return;
    setError(null);
    setIsSubmitting(true);
    try {
      const created = await createPhase6CommunicationApi(buildClient()).createConversation(
        selectedProjectId,
        newConvTitle.trim()
      );
      setNewConvTitle("");
      await loadProjectComms(selectedProjectId);
      setSelectedConvId(created.conversation_id);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleSendMessage(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedProjectId || !msgBody.trim()) return;
    setError(null);
    setIsSubmitting(true);
    try {
      await createPhase6CommunicationApi(buildClient()).postMessage(selectedProjectId, {
        body: msgBody.trim(),
        conversation_id: selectedConvId || undefined,
        attachment_document_id: msgAttachmentId || undefined,
      });
      setMsgBody("");
      setMsgAttachmentId("");
      const msgs = await createPhase6CommunicationApi(buildClient()).listMessages(
        selectedProjectId,
        selectedConvId || undefined
      );
      setMessages(msgs);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleOpenAttachment(documentId: string) {
    try {
      const link = await createPhase4ExecutionApi(buildClient()).getExpiringDownloadLink(
        documentId
      );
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

  async function handleMarkRead(notificationId: string) {
    try {
      await createPhase6CommunicationApi(buildClient()).markNotificationRead(notificationId);
      await loadNotificationsAndAnnouncements();
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  async function handleMarkAllRead() {
    try {
      await createPhase6CommunicationApi(buildClient()).markAllNotificationsRead();
      await loadNotificationsAndAnnouncements();
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  async function handleOpenDispute(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedProjectId) return;
    setError(null);
    setSuccessNote(null);
    setIsSubmitting(true);
    try {
      const created = await createPhase6CommunicationApi(buildClient()).openDispute(
        selectedProjectId,
        {
          category: disputeCategory,
          severity: disputeSeverity,
          title: disputeTitle.trim(),
          description: disputeDescription.trim(),
          milestone_id: disputeMilestoneId || undefined,
          hold_project_payouts: holdPayouts,
          evidence_document_ids: disputeDocId ? [disputeDocId] : [],
        }
      );
      setDisputeTitle("");
      setDisputeDescription("");
      setDisputeMilestoneId("");
      setDisputeDocId("");
      setHoldPayouts(false);
      setSuccessNote(`Dispute ${created.dispute_number} filed and assigned for Operations review.`);
      await loadProjectComms(selectedProjectId);
      setSelectedDisputeId(created.dispute_id);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handlePostDisputeResponse(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedDisputeId || !responseBody.trim()) return;
    setError(null);
    setIsSubmitting(true);
    try {
      await createPhase6CommunicationApi(buildClient()).respondToDispute(
        selectedDisputeId,
        responseBody.trim()
      );
      setResponseBody("");
      if (selectedProjectId) await loadProjectComms(selectedProjectId);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  const visibleMessages = selectedConvId
    ? messages.filter((m) => m.conversation_id === selectedConvId)
    : messages;
  const activeDispute = disputes.find((d) => d.dispute_id === selectedDisputeId) ?? disputes[0];

  return (
    <AppShell
      portal="investor"
      navItems={NAV_ITEMS}
      headerActions={
        <StatusBadge
          label={`${unreadCount} Unread Alert${unreadCount === 1 ? "" : "s"}`}
          tone={unreadCount > 0 ? "gold" : "neutral"}
        />
      }
    >
      <div className="space-y-6">
        <section className="grid gap-4 sm:grid-cols-3">
          <KpiCard
            label="Unread Notifications"
            value={String(unreadCount)}
            caption="Milestone, inspection & payment alerts"
          />
          <KpiCard
            label="Project Threads"
            value={String(conversations.length)}
            caption="Auditable project-scoped discussions"
          />
          <KpiCard
            label="Open Disputes"
            value={String(disputes.filter((d) => d.status !== "resolved" && d.status !== "closed").length)}
            caption="Protected by Operations & payout-hold rules"
          />
        </section>

        {error && (
          <ErrorState
            title="Communication action notice"
            message={error.message}
            requestId={error.requestId}
            onRetry={() => void loadInitial()}
          />
        )}

        {successNote && (
          <AlertBanner tone="gold" title="Recorded" message={successNote} />
        )}

        <div className="flex flex-wrap items-center justify-between gap-4">
          <SegmentedTabs<TabKey>
            ariaLabel="Communication sections"
            value={tab}
            onChange={setTab}
            tabs={[
              { value: "messages", label: "Project Messages", count: messages.length },
              { value: "notifications", label: "Notifications & Alerts", count: unreadCount },
              { value: "disputes", label: "Complaints & Disputes", count: disputes.length },
            ]}
          />

          {projects.length > 0 && tab !== "notifications" && (
            <div className="w-full sm:w-80">
              <SelectInput
                label="Active Project"
                options={projects.map((p) => ({
                  value: p.project_id,
                  label: `${p.project_code} — ${p.title}`,
                }))}
                value={selectedProjectId}
                onChange={(e) => {
                  setSelectedProjectId(e.target.value);
                  void loadProjectComms(e.target.value);
                }}
              />
            </div>
          )}
        </div>

        {isLoading ? (
          <Card>
            <LoadingSkeleton rows={4} />
          </Card>
        ) : tab === "messages" ? (
          !selectedProjectId ? (
            <Card>
              <EmptyState
                title="No projects available"
                description="Create a project request first to message assigned professionals and project managers."
              />
            </Card>
          ) : (
            <div className="grid gap-6 lg:grid-cols-3">
              <Card title="Conversations" subtitle="Project-scoped communication channels">
                <div className="space-y-2">
                  {conversations.length === 0 ? (
                    <p className="text-xs text-[#526277]">
                      Default channel opens automatically when you send your first message.
                    </p>
                  ) : (
                    conversations.map((c) => (
                      <button
                        key={c.conversation_id}
                        type="button"
                        onClick={() => setSelectedConvId(c.conversation_id)}
                        className={`w-full rounded-[8px] border p-3 text-left text-xs transition-colors ${
                          selectedConvId === c.conversation_id
                            ? "border-[#102B50] bg-[#E8F0FC]/60 font-semibold text-[#102B50]"
                            : "border-[#D3DCE6] hover:bg-[#F4F7FA]"
                        }`}
                      >
                        <p>{c.title}</p>
                        <p className="mt-0.5 text-[11px] font-normal text-[#526277]">
                          {c.conversation_type.replace(/_/g, " ")}
                        </p>
                      </button>
                    ))
                  )}
                </div>

                <form onSubmit={handleCreateConversation} className="mt-4 space-y-2 border-t border-[#E9EEF4] pt-4">
                  <TextInput
                    label="New Topic Thread"
                    placeholder="e.g. Foundation Steel Schedule"
                    value={newConvTitle}
                    onChange={(e) => setNewConvTitle(e.target.value)}
                  />
                  <Button type="submit" variant="outline" isLoading={isSubmitting}>
                    Create Thread
                  </Button>
                </form>
              </Card>

              <Card
                className="lg:col-span-2"
                title="Message Thread"
                subtitle="Attachments link strictly to scanned Private Document Vault files"
              >
                <div className="space-y-5">
                  <MessageThread
                    messages={visibleMessages}
                    currentUserId={currentUserId}
                    onOpenAttachment={handleOpenAttachment}
                  />

                  <form onSubmit={handleSendMessage} className="space-y-3 border-t border-[#E9EEF4] pt-4">
                    <TextareaInput
                      label="Send Message"
                      rows={3}
                      required
                      placeholder="Write a clear update or question for your assigned team..."
                      value={msgBody}
                      onChange={(e) => setMsgBody(e.target.value)}
                    />
                    {vaultDocs.length > 0 && (
                      <SelectInput
                        label="Attach Vault Document (Optional)"
                        options={[
                          { value: "", label: "No attachment" },
                          ...vaultDocs.map((d) => ({
                            value: d.document_id,
                            label: `${d.title} (v${d.current_version_number})`,
                          })),
                        ]}
                        value={msgAttachmentId}
                        onChange={(e) => setMsgAttachmentId(e.target.value)}
                      />
                    )}
                    <Button type="submit" variant="primary" isLoading={isSubmitting}>
                      Send Message
                    </Button>
                  </form>
                </div>
              </Card>
            </div>
          )
        ) : tab === "notifications" ? (
          <div className="grid gap-6 lg:grid-cols-3">
            <Card
              className="lg:col-span-2"
              title="Notification Centre"
              subtitle="All milestone, inspection, payment and dispute updates"
              action={
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    onClick={() => {
                      const next = !unreadOnly;
                      setUnreadOnly(next);
                      void createPhase6CommunicationApi(buildClient())
                        .listNotifications({ unreadOnly: next })
                        .then(setNotifications);
                    }}
                  >
                    {unreadOnly ? "Show All" : "Unread Only"}
                  </Button>
                  <Button variant="primary" onClick={() => void handleMarkAllRead()}>
                    Mark All Read
                  </Button>
                </div>
              }
            >
              <NotificationList items={notifications} onMarkRead={handleMarkRead} />
            </Card>

            <Card title="Platform Announcements" subtitle="Country and operations notices">
              {announcements.length === 0 ? (
                <EmptyState
                  title="No announcements"
                  description="Operational and regulatory announcements will appear here."
                />
              ) : (
                <ul className="space-y-3">
                  {announcements.map((a) => (
                    <li key={a.announcement_id} className="rounded-[10px] border border-[#D3DCE6] p-3 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <StatusBadge
                          label={a.severity.toUpperCase()}
                          tone={a.severity === "critical" ? "danger" : a.severity === "warning" ? "warning" : "info"}
                        />
                        <span className="text-[11px] text-[#526277]">
                          {a.target_country_iso ?? "All Markets"}
                        </span>
                      </div>
                      <p className="mt-1.5 font-semibold text-[#102B50]">{a.title}</p>
                      <p className="mt-1 text-[#526277]">{a.body}</p>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        ) : (
          <div className="grid gap-6 lg:grid-cols-2">
            <Card
              title="Raise Complaint or Dispute"
              subtitle="Linked to project, milestone or payment instruction with preserved audit history"
            >
              {!selectedProjectId ? (
                <EmptyState title="Select a project" description="Choose a project to file a formal complaint." />
              ) : (
                <form onSubmit={handleOpenDispute} className="space-y-3.5">
                  <div className="grid gap-3 sm:grid-cols-2">
                    <SelectInput
                      label="Category"
                      options={(Object.keys(DISPUTE_CATEGORY_LABELS) as DisputeCategory[]).map((k) => ({
                        value: k,
                        label: DISPUTE_CATEGORY_LABELS[k],
                      }))}
                      value={disputeCategory}
                      onChange={(e) => setDisputeCategory(e.target.value as DisputeCategory)}
                    />
                    <SelectInput
                      label="Severity"
                      options={[
                        { value: "low", label: "Low" },
                        { value: "medium", label: "Medium" },
                        { value: "high", label: "High" },
                        { value: "critical", label: "Critical" },
                      ]}
                      value={disputeSeverity}
                      onChange={(e) => setDisputeSeverity(e.target.value as DisputeSeverity)}
                    />
                  </div>
                  <TextInput
                    label="Summary Title"
                    required
                    minLength={5}
                    placeholder="e.g. Slab reinforcement spacing does not match structural drawing"
                    value={disputeTitle}
                    onChange={(e) => setDisputeTitle(e.target.value)}
                  />
                  <TextareaInput
                    label="Detailed Description"
                    rows={4}
                    required
                    minLength={15}
                    placeholder="Describe the issue, dates, and expected corrective action..."
                    value={disputeDescription}
                    onChange={(e) => setDisputeDescription(e.target.value)}
                  />
                  {milestones.length > 0 && (
                    <SelectInput
                      label="Related Milestone (Optional)"
                      options={[
                        { value: "", label: "None" },
                        ...milestones.map((m) => ({
                          value: m.milestone_id,
                          label: `#${m.sequence_number} — ${m.title}`,
                        })),
                      ]}
                      value={disputeMilestoneId}
                      onChange={(e) => setDisputeMilestoneId(e.target.value)}
                    />
                  )}
                  {vaultDocs.length > 0 && (
                    <SelectInput
                      label="Initial Evidence Document (Optional)"
                      options={[
                        { value: "", label: "None" },
                        ...vaultDocs.map((d) => ({
                          value: d.document_id,
                          label: `${d.title} (v${d.current_version_number})`,
                        })),
                      ]}
                      value={disputeDocId}
                      onChange={(e) => setDisputeDocId(e.target.value)}
                    />
                  )}
                  <label className="flex items-center gap-2 text-xs text-[#253447]">
                    <input
                      type="checkbox"
                      checked={holdPayouts}
                      onChange={(e) => setHoldPayouts(e.target.checked)}
                    />
                    Place project on payout hold until Operations resolves this dispute
                  </label>
                  <Button type="submit" variant="primary" isLoading={isSubmitting}>
                    Submit Formal Dispute
                  </Button>
                </form>
              )}
            </Card>

            <Card title="Dispute Dossier & History" subtitle="Immutable complaint, evidence and resolution log">
              {disputes.length === 0 ? (
                <EmptyState
                  title="No disputes on this project"
                  description="Any complaints raised on this project and their Operations resolution trail appear here."
                />
              ) : (
                <div className="space-y-4">
                  <SelectInput
                    label="Select Dispute"
                    options={disputes.map((d) => ({
                      value: d.dispute_id,
                      label: `${d.dispute_number} — ${d.title}`,
                    }))}
                    value={activeDispute?.dispute_id ?? ""}
                    onChange={(e) => setSelectedDisputeId(e.target.value)}
                  />
                  {activeDispute && (
                    <>
                      <div className="flex flex-wrap items-center gap-2">
                        <DisputeStatusPill status={activeDispute.status} />
                        <DisputeSeverityPill severity={activeDispute.severity} />
                        {activeDispute.hold_project_payouts && (
                          <StatusBadge label="Payout Hold Active" tone="danger" />
                        )}
                      </div>

                      <DisputeTimeline
                        openedAt={activeDispute.created_at}
                        description={activeDispute.description}
                        entries={activeDispute.responses}
                      />

                      {activeDispute.evidence_items.length > 0 && (
                        <div className="rounded-[8px] bg-[#F4F7FA] p-3 text-xs space-y-1">
                          <p className="font-semibold text-[#102B50]">
                            Attached Vault Evidence ({activeDispute.evidence_items.length})
                          </p>
                          {activeDispute.evidence_items.map((ev) => (
                            <div key={ev.evidence_id} className="flex items-center justify-between gap-2">
                              <span>{ev.evidence_note}</span>
                              <button
                                type="button"
                                onClick={() => void handleOpenAttachment(ev.document_id)}
                                className="font-medium text-[#1E5AA8] hover:underline"
                              >
                                View Document
                              </button>
                            </div>
                          ))}
                        </div>
                      )}

                      {activeDispute.status !== "resolved" && activeDispute.status !== "closed" && (
                        <form onSubmit={handlePostDisputeResponse} className="space-y-2 border-t border-[#E9EEF4] pt-3">
                          <TextareaInput
                            label="Add Follow-up Response"
                            rows={2}
                            required
                            minLength={3}
                            value={responseBody}
                            onChange={(e) => setResponseBody(e.target.value)}
                          />
                          <Button type="submit" variant="outline" isLoading={isSubmitting}>
                            Post Response
                          </Button>
                        </form>
                      )}
                    </>
                  )}
                </div>
              )}
            </Card>
          </div>
        )}
      </div>
    </AppShell>
  );
}
