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
} from "@dph/design-system";
import {
  AnnouncementItemDto,
  ConversationItemDto,
  createPhase2AuthApi,
  createPhase3ProjectsApi,
  createPhase4ExecutionApi,
  createPhase6CommunicationApi,
  DisputeItemDto,
  DocumentItemDto,
  DphApiClient,
  DphApiClientError,
  MessageItemDto,
  NotificationItemDto,
  ProjectSummaryItemDto,
} from "@dph/api-client";

const NAV_ITEMS = [
  { label: "Operations Workspace", href: "/" },
  { label: "Invoices & Payout Status", href: "/payouts" },
  { label: "Execution, Milestones & Inspections", href: "/execution" },
  { label: "Messages, Alerts & Disputes", href: "/communications", active: true },
  { label: "RFP Opportunities & Quotations", href: "/opportunities" },
  { label: "Credentials & Licences", href: "/onboarding/credentials" },
] as const;

type TabKey = "messages" | "notifications" | "disputes";

export default function ProfessionalCommunicationsPage() {
  const [tab, setTab] = useState<TabKey>("messages");
  const [currentUserId, setCurrentUserId] = useState<string | null>(null);
  const [projects, setProjects] = useState<ProjectSummaryItemDto[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState("");

  const [conversations, setConversations] = useState<ConversationItemDto[]>([]);
  const [selectedConvId, setSelectedConvId] = useState("");
  const [messages, setMessages] = useState<MessageItemDto[]>([]);
  const [vaultDocs, setVaultDocs] = useState<DocumentItemDto[]>([]);
  const [msgBody, setMsgBody] = useState("");
  const [msgAttachmentId, setMsgAttachmentId] = useState("");

  const [notifications, setNotifications] = useState<NotificationItemDto[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [announcements, setAnnouncements] = useState<AnnouncementItemDto[]>([]);

  const [disputes, setDisputes] = useState<DisputeItemDto[]>([]);
  const [selectedDisputeId, setSelectedDisputeId] = useState("");
  const [responseBody, setResponseBody] = useState("");
  const [evidenceDocId, setEvidenceDocId] = useState("");
  const [evidenceNote, setEvidenceNote] = useState("");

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

  async function loadAlerts() {
    const commApi = createPhase6CommunicationApi(buildClient());
    const [notifs, countRes, anns] = await Promise.all([
      commApi.listNotifications(),
      commApi.getUnreadNotificationCount(),
      commApi.listAnnouncements(),
    ]);
    setNotifications(notifs);
    setUnreadCount(countRes.unread_count);
    setAnnouncements(anns);
  }

  async function loadProjectData(projectId: string) {
    const client = buildClient();
    const commApi = createPhase6CommunicationApi(client);
    const execApi = createPhase4ExecutionApi(client);
    const [convs, msgs, docs, dsps] = await Promise.all([
      commApi.listConversations(projectId),
      commApi.listMessages(projectId),
      execApi.listProjectDocuments(projectId),
      commApi.listProjectDisputes(projectId),
    ]);
    setConversations(convs);
    setSelectedConvId(convs[0]?.conversation_id ?? "");
    setMessages(msgs);
    setVaultDocs(docs);
    setDisputes(dsps);
    setSelectedDisputeId(dsps[0]?.dispute_id ?? "");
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
      await loadAlerts();
      if (projs[0]) {
        setSelectedProjectId(projs[0].project_id);
        await loadProjectData(projs[0].project_id);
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

  async function handleRespondDispute(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedDisputeId || !responseBody.trim()) return;
    setError(null);
    setSuccessNote(null);
    setIsSubmitting(true);
    try {
      await createPhase6CommunicationApi(buildClient()).respondToDispute(
        selectedDisputeId,
        responseBody.trim()
      );
      setResponseBody("");
      setSuccessNote("Response recorded on dispute dossier.");
      if (selectedProjectId) await loadProjectData(selectedProjectId);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleAttachEvidence(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedDisputeId || !evidenceDocId || !evidenceNote.trim()) return;
    setError(null);
    setSuccessNote(null);
    setIsSubmitting(true);
    try {
      await createPhase6CommunicationApi(buildClient()).attachDisputeEvidence(
        selectedDisputeId,
        evidenceDocId,
        evidenceNote.trim()
      );
      setEvidenceDocId("");
      setEvidenceNote("");
      setSuccessNote("Vault evidence attached to dispute.");
      if (selectedProjectId) await loadProjectData(selectedProjectId);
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
      portal="professional"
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
          <KpiCard label="Assigned Projects" value={String(projects.length)} caption="Active project channels" />
          <KpiCard label="Unread Notifications" value={String(unreadCount)} caption="Investor & Operations updates" />
          <KpiCard
            label="Project Disputes"
            value={String(disputes.length)}
            caption="Submit formal responses & evidence"
          />
        </section>

        {error && (
          <ErrorState
            title="Communication error"
            message={error.message}
            requestId={error.requestId}
            onRetry={() => void loadInitial()}
          />
        )}
        {successNote && <AlertBanner tone="info" title="Updated" message={successNote} />}

        <div className="flex flex-wrap items-center justify-between gap-4">
          <SegmentedTabs<TabKey>
            ariaLabel="Professional communications"
            value={tab}
            onChange={setTab}
            tabs={[
              { value: "messages", label: "Investor Messages", count: messages.length },
              { value: "notifications", label: "Notifications", count: unreadCount },
              { value: "disputes", label: "Dispute Responses", count: disputes.length },
            ]}
          />
          {projects.length > 0 && tab !== "notifications" && (
            <div className="w-full sm:w-80">
              <SelectInput
                label="Assigned Project"
                options={projects.map((p) => ({
                  value: p.project_id,
                  label: `${p.project_code} — ${p.title}`,
                }))}
                value={selectedProjectId}
                onChange={(e) => {
                  setSelectedProjectId(e.target.value);
                  void loadProjectData(e.target.value);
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
                title="No assigned projects"
                description="Once an investor awards a proposal or contract, project messaging appears here."
              />
            </Card>
          ) : (
            <div className="grid gap-6 lg:grid-cols-3">
              <Card title="Project Channels">
                <div className="space-y-2">
                  {conversations.map((c) => (
                    <button
                      key={c.conversation_id}
                      type="button"
                      onClick={() => setSelectedConvId(c.conversation_id)}
                      className={`w-full rounded-[8px] border p-3 text-left text-xs ${
                        selectedConvId === c.conversation_id
                          ? "border-[#102B50] bg-[#E8F0FC]/60 font-semibold text-[#102B50]"
                          : "border-[#D3DCE6] hover:bg-[#F4F7FA]"
                      }`}
                    >
                      {c.title}
                    </button>
                  ))}
                  {conversations.length === 0 && (
                    <p className="text-xs text-[#526277]">Default channel starts on your first reply.</p>
                  )}
                </div>
              </Card>
              <Card className="lg:col-span-2" title="Investor–Professional Thread">
                <div className="space-y-5">
                  <MessageThread
                    messages={visibleMessages}
                    currentUserId={currentUserId}
                    onOpenAttachment={handleOpenAttachment}
                  />
                  <form onSubmit={handleSendMessage} className="space-y-3 border-t border-[#E9EEF4] pt-4">
                    <TextareaInput
                      label="Reply to Investor & Project Team"
                      rows={3}
                      required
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
              title="Notifications"
              action={
                <Button
                  variant="outline"
                  onClick={() =>
                    void createPhase6CommunicationApi(buildClient())
                      .markAllNotificationsRead()
                      .then(() => loadAlerts())
                  }
                >
                  Mark All Read
                </Button>
              }
            >
              <NotificationList
                items={notifications}
                onMarkRead={(id) =>
                  void createPhase6CommunicationApi(buildClient())
                    .markNotificationRead(id)
                    .then(() => loadAlerts())
                }
              />
            </Card>
            <Card title="Operations Announcements">
              {announcements.length === 0 ? (
                <EmptyState title="None" description="No active announcements." />
              ) : (
                <ul className="space-y-3 text-xs">
                  {announcements.map((a) => (
                    <li key={a.announcement_id} className="rounded-[8px] border border-[#D3DCE6] p-3">
                      <p className="font-semibold text-[#102B50]">{a.title}</p>
                      <p className="mt-1 text-[#526277]">{a.body}</p>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        ) : disputes.length === 0 ? (
          <Card>
            <EmptyState
              title="No disputes on this project"
              description="If a complaint is raised, you can submit your formal response and supporting Vault evidence here."
            />
          </Card>
        ) : (
          <div className="grid gap-6 lg:grid-cols-2">
            <Card title="Dispute Dossier">
              <div className="space-y-4">
                <SelectInput
                  label="Dispute"
                  options={disputes.map((d) => ({
                    value: d.dispute_id,
                    label: `${d.dispute_number} — ${d.title}`,
                  }))}
                  value={activeDispute?.dispute_id ?? ""}
                  onChange={(e) => setSelectedDisputeId(e.target.value)}
                />
                {activeDispute && (
                  <>
                    <div className="flex flex-wrap gap-2">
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
                  </>
                )}
              </div>
            </Card>
            <Card title="Submit Formal Response & Evidence">
              {activeDispute &&
              activeDispute.status !== "resolved" &&
              activeDispute.status !== "closed" ? (
                <div className="space-y-5">
                  <form onSubmit={handleRespondDispute} className="space-y-3">
                    <TextareaInput
                      label="Professional Response"
                      rows={4}
                      required
                      minLength={3}
                      placeholder="Provide factual clarification or corrective work schedule..."
                      value={responseBody}
                      onChange={(e) => setResponseBody(e.target.value)}
                    />
                    <Button type="submit" variant="primary" isLoading={isSubmitting}>
                      Submit Response
                    </Button>
                  </form>
                  {vaultDocs.length > 0 && (
                    <form
                      onSubmit={handleAttachEvidence}
                      className="space-y-3 border-t border-[#E9EEF4] pt-4"
                    >
                      <SelectInput
                        label="Attach Vault Evidence"
                        options={[
                          { value: "", label: "Select clean Vault document" },
                          ...vaultDocs.map((d) => ({
                            value: d.document_id,
                            label: `${d.title} (v${d.current_version_number})`,
                          })),
                        ]}
                        value={evidenceDocId}
                        onChange={(e) => setEvidenceDocId(e.target.value)}
                      />
                      <TextareaInput
                        label="Evidence Note"
                        rows={2}
                        required
                        minLength={3}
                        value={evidenceNote}
                        onChange={(e) => setEvidenceNote(e.target.value)}
                      />
                      <Button type="submit" variant="outline" isLoading={isSubmitting}>
                        Attach Evidence
                      </Button>
                    </form>
                  )}
                </div>
              ) : (
                <EmptyState
                  title="Dispute closed"
                  description="This dispute has already been resolved and its record is archived."
                />
              )}
            </Card>
          </div>
        )}
      </div>
    </AppShell>
  );
}
