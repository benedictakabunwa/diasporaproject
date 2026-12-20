import React from "react";
import { BadgeTone, Button, StatusBadge } from "./Primitives";

/* -------------------------------------------------------------------------- */
/* Status pills                                                               */
/* -------------------------------------------------------------------------- */

const DISPUTE_STATUS_META: Record<string, { label: string; tone: BadgeTone }> = {
  open: { label: "Open — Awaiting Review", tone: "warning" },
  under_review: { label: "Under Operations Review", tone: "info" },
  awaiting_response: { label: "Awaiting Party Response", tone: "gold" },
  escalated: { label: "Escalated", tone: "danger" },
  resolved: { label: "Resolved", tone: "success" },
  closed: { label: "Closed", tone: "neutral" },
};

export function DisputeStatusPill({ status }: { status: string }) {
  const meta = DISPUTE_STATUS_META[status] ?? { label: status, tone: "neutral" as BadgeTone };
  return <StatusBadge label={meta.label} tone={meta.tone} />;
}

const DISPUTE_SEVERITY_META: Record<string, { label: string; tone: BadgeTone }> = {
  low: { label: "Low", tone: "neutral" },
  medium: { label: "Medium", tone: "info" },
  high: { label: "High", tone: "warning" },
  critical: { label: "Critical", tone: "danger" },
};

export function DisputeSeverityPill({ severity }: { severity: string }) {
  const meta = DISPUTE_SEVERITY_META[severity] ?? {
    label: severity,
    tone: "neutral" as BadgeTone,
  };
  return <StatusBadge label={`Severity: ${meta.label}`} tone={meta.tone} />;
}

const NOTIFICATION_CATEGORY_META: Record<string, { label: string; tone: BadgeTone }> = {
  message: { label: "Message", tone: "info" },
  milestone: { label: "Milestone", tone: "gold" },
  inspection: { label: "Inspection", tone: "warning" },
  payment: { label: "Payment", tone: "success" },
  dispute: { label: "Dispute", tone: "danger" },
  verification: { label: "Verification", tone: "info" },
  announcement: { label: "Announcement", tone: "neutral" },
  project: { label: "Project", tone: "neutral" },
};

export function NotificationCategoryBadge({ category }: { category: string }) {
  const meta = NOTIFICATION_CATEGORY_META[category] ?? {
    label: category,
    tone: "neutral" as BadgeTone,
  };
  return <StatusBadge label={meta.label} tone={meta.tone} />;
}

/* -------------------------------------------------------------------------- */
/* Tabs                                                                       */
/* -------------------------------------------------------------------------- */

export function SegmentedTabs<T extends string>({
  tabs,
  value,
  onChange,
  ariaLabel,
}: {
  tabs: readonly { value: T; label: string; count?: number }[];
  value: T;
  onChange: (next: T) => void;
  ariaLabel: string;
}) {
  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      className="inline-flex flex-wrap gap-1 rounded-[10px] border border-[#D3DCE6] bg-white p-1"
    >
      {tabs.map((tab) => {
        const selected = tab.value === value;
        return (
          <button
            key={tab.value}
            type="button"
            role="tab"
            aria-selected={selected}
            onClick={() => onChange(tab.value)}
            className={`rounded-[8px] px-3.5 py-1.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#102B50] ${
              selected ? "bg-[#102B50] text-white" : "text-[#526277] hover:bg-[#F4F7FA]"
            }`}
          >
            {tab.label}
            {typeof tab.count === "number" && (
              <span
                className={`ml-2 rounded-full px-1.5 text-[11px] tabular-nums ${
                  selected ? "bg-[#D6A84F] text-[#102B50]" : "bg-[#E9EEF4] text-[#526277]"
                }`}
              >
                {tab.count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* Formatting helpers                                                         */
/* -------------------------------------------------------------------------- */

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function humanize(slug: string): string {
  return slug.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

/* -------------------------------------------------------------------------- */
/* Message thread                                                             */
/* -------------------------------------------------------------------------- */

export interface ThreadMessage {
  message_id: string;
  sender_user_id: string;
  sender_name: string;
  body: string;
  attachment_file_name: string | null;
  attachment_document_id: string | null;
  is_system_event: boolean;
  created_at: string;
}

export function MessageThread({
  messages,
  currentUserId,
  onOpenAttachment,
}: {
  messages: readonly ThreadMessage[];
  currentUserId?: string | null;
  onOpenAttachment?: (documentId: string) => void;
}) {
  if (messages.length === 0) {
    return (
      <div className="rounded-[10px] border border-dashed border-[#D3DCE6] bg-[#F4F7FA] px-6 py-10 text-center">
        <p className="text-sm font-semibold text-[#253447]">No messages yet</p>
        <p className="mt-1 text-xs text-[#526277]">
          Start the conversation. Every message is kept as a permanent project record.
        </p>
      </div>
    );
  }

  return (
    <ol className="space-y-3" aria-label="Project messages">
      {messages.map((m) => {
        if (m.is_system_event) {
          return (
            <li key={m.message_id} className="text-center text-[11px] text-[#526277]">
              <span className="rounded-full bg-[#E9EEF4] px-3 py-1">
                {m.body} · {formatDateTime(m.created_at)}
              </span>
            </li>
          );
        }
        const mine = currentUserId != null && m.sender_user_id === currentUserId;
        return (
          <li key={m.message_id} className={`flex ${mine ? "justify-end" : "justify-start"}`}>
            <div
              className={`max-w-[85%] rounded-[12px] px-4 py-2.5 text-sm sm:max-w-[70%] ${
                mine
                  ? "rounded-br-[4px] bg-[#102B50] text-white"
                  : "rounded-bl-[4px] border border-[#D3DCE6] bg-white text-[#253447]"
              }`}
            >
              <p className={`text-[11px] font-semibold ${mine ? "text-[#E2BC72]" : "text-[#102B50]"}`}>
                {mine ? "You" : m.sender_name}
              </p>
              <p className="mt-0.5 whitespace-pre-wrap break-words">{m.body}</p>
              {m.attachment_document_id && (
                <button
                  type="button"
                  onClick={() => onOpenAttachment?.(m.attachment_document_id as string)}
                  className={`mt-2 inline-flex items-center gap-1.5 rounded-[6px] px-2 py-1 text-[11px] font-medium underline-offset-2 hover:underline ${
                    mine ? "bg-white/10 text-white" : "bg-[#F4F7FA] text-[#1E5AA8]"
                  }`}
                >
                  <span aria-hidden>📎</span>
                  {m.attachment_file_name ?? "Vault attachment"}
                </button>
              )}
              <p className={`mt-1 text-[10px] ${mine ? "text-slate-300" : "text-[#526277]"}`}>
                {formatDateTime(m.created_at)}
              </p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}

/* -------------------------------------------------------------------------- */
/* Notification list                                                          */
/* -------------------------------------------------------------------------- */

export interface NotificationListItem {
  notification_id: string;
  category: string;
  title: string;
  body: string;
  action_url: string | null;
  channels_dispatched: string[];
  is_sandbox: boolean;
  is_read: boolean;
  created_at: string;
}

export function NotificationList({
  items,
  onMarkRead,
}: {
  items: readonly NotificationListItem[];
  onMarkRead?: (notificationId: string) => void;
}) {
  if (items.length === 0) {
    return (
      <div className="rounded-[10px] border border-dashed border-[#D3DCE6] bg-[#F4F7FA] px-6 py-10 text-center">
        <p className="text-sm font-semibold text-[#253447]">You're all caught up</p>
        <p className="mt-1 text-xs text-[#526277]">
          Milestone, inspection, payment and dispute updates will appear here.
        </p>
      </div>
    );
  }
  return (
    <ul className="divide-y divide-[#E9EEF4]" aria-label="Notifications">
      {items.map((n) => (
        <li
          key={n.notification_id}
          className={`flex flex-wrap items-start justify-between gap-3 py-3 ${
            n.is_read ? "" : "bg-[#FAF3E3]/40 -mx-2 px-2 rounded-[8px]"
          }`}
        >
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              {!n.is_read && (
                <span className="h-2 w-2 rounded-full bg-[#D6A84F]" aria-label="Unread" />
              )}
              <NotificationCategoryBadge category={n.category} />
              <span className="text-[11px] text-[#526277]">{formatDateTime(n.created_at)}</span>
            </div>
            <p className="mt-1 text-sm font-semibold text-[#253447]">{n.title}</p>
            <p className="mt-0.5 text-xs text-[#526277] line-clamp-2">{n.body}</p>
            <p className="mt-1 text-[10px] text-[#526277]">
              Channels: {n.channels_dispatched.map(humanize).join(", ") || "In-app"}
              {n.is_sandbox && " · Sandbox delivery (no real email, SMS or push was sent)"}
            </p>
          </div>
          <div className="flex items-center gap-2">
            {n.action_url && (
              <a
                href={n.action_url}
                className="text-xs font-medium text-[#1E5AA8] hover:underline"
              >
                Open
              </a>
            )}
            {!n.is_read && onMarkRead && (
              <Button variant="outline" onClick={() => onMarkRead(n.notification_id)}>
                Mark read
              </Button>
            )}
          </div>
        </li>
      ))}
    </ul>
  );
}

/* -------------------------------------------------------------------------- */
/* Dispute timeline                                                           */
/* -------------------------------------------------------------------------- */

export interface DisputeTimelineEntry {
  response_id: string;
  author_role_context: string;
  response_type: string;
  body: string;
  created_at: string;
}

const RESPONSE_TYPE_TONE: Record<string, BadgeTone> = {
  party_response: "info",
  officer_review: "gold",
  escalation: "danger",
  resolution: "success",
};

export function DisputeTimeline({
  openedAt,
  description,
  entries,
}: {
  openedAt: string;
  description: string;
  entries: readonly DisputeTimelineEntry[];
}) {
  return (
    <ol className="relative space-y-4 border-l-2 border-[#E9EEF4] pl-5" aria-label="Dispute history">
      <li className="relative">
        <span className="absolute -left-[27px] top-1 h-3 w-3 rounded-full border-2 border-white bg-[#102B50]" />
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge label="Complaint filed" tone="neutral" />
          <span className="text-[11px] text-[#526277]">{formatDateTime(openedAt)}</span>
        </div>
        <p className="mt-1 whitespace-pre-wrap text-sm text-[#253447]">{description}</p>
      </li>
      {entries.map((e) => (
        <li key={e.response_id} className="relative">
          <span className="absolute -left-[27px] top-1 h-3 w-3 rounded-full border-2 border-white bg-[#D6A84F]" />
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge
              label={humanize(e.response_type)}
              tone={RESPONSE_TYPE_TONE[e.response_type] ?? "neutral"}
            />
            <span className="text-[11px] font-medium text-[#253447]">
              {humanize(e.author_role_context)}
            </span>
            <span className="text-[11px] text-[#526277]">{formatDateTime(e.created_at)}</span>
          </div>
          <p className="mt-1 whitespace-pre-wrap text-sm text-[#253447]">{e.body}</p>
        </li>
      ))}
    </ol>
  );
}
