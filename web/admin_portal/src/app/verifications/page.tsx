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
  SelectInput,
  StatusBadge,
  TextareaInput,
  VerificationStatusPill,
} from "@dph/design-system";
import {
  AdminVerificationQueueItemDto,
  createPhase2AuthApi,
  DphApiClient,
  DphApiClientError,
  VerificationDecisionStatus,
} from "@dph/api-client";

const ADMIN_VERIFICATION_NAV = [
  { label: "Operations Command", href: "/" },
  { label: "KYC & Licence Verification", href: "/verifications", active: true },
  { label: "Officer Sign In", href: "/auth/login" },
] as const;

const DECISION_OPTIONS: readonly { value: VerificationDecisionStatus; label: string }[] = [
  { value: "under_review", label: "Under Review — Active Investigation" },
  { value: "verified", label: "Verified — Grant Verified Status" },
  { value: "rejected", label: "Rejected — Deficient or Unconfirmed Evidence" },
  { value: "suspended", label: "Suspended — Revoke Active Credential" },
  { value: "expired", label: "Expired — Practising Licence Lapsed" },
];

export default function AdminVerificationOfficerQueuePage() {
  const [items, setItems] = useState<AdminVerificationQueueItemDto[]>([]);
  const [selected, setSelected] = useState<AdminVerificationQueueItemDto | null>(null);
  const [decisionStatus, setDecisionStatus] = useState<VerificationDecisionStatus>("under_review");
  const [reviewNotes, setReviewNotes] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<{ message: string; requestId?: string } | null>(null);

  function getApi() {
    return createPhase2AuthApi(
      new DphApiClient({
        baseUrl: process.env.NEXT_PUBLIC_API_BASE_URL,
        getAccessToken: () =>
          typeof window !== "undefined"
            ? sessionStorage.getItem("dph_admin_access_token")
            : null,
      })
    );
  }

  async function loadQueue() {
    setIsLoading(true);
    setError(null);
    try {
      const queue = await getApi().listVerificationQueue();
      setItems(queue);
      if (queue[0]) setSelected(queue[0]);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      } else {
        setError({
          message:
            "Sign in with a Verification Officer, Compliance Officer, or Admin account to load the live queue.",
        });
      }
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    void loadQueue();
  }, []);

  async function handleDecision(e: React.FormEvent) {
    e.preventDefault();
    if (!selected) return;
    setIsSaving(true);
    setError(null);
    try {
      const updated = await getApi().decideVerification(
        selected.request_id,
        decisionStatus,
        reviewNotes
      );
      setItems((prev) =>
        prev.map((it) => (it.request_id === updated.request_id ? updated : it))
      );
      setSelected(updated);
      setReviewNotes("");
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <AppShell
      portal="admin"
      navItems={ADMIN_VERIFICATION_NAV}
      headerActions={
        <div className="flex items-center gap-2">
          <Button variant="outline" onClick={() => void loadQueue()}>
            Refresh Queue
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
          title="Separation of Duties & Audit Policy"
          message="Self-verification is blocked at the API layer. Every transition across Submitted, Under Review, Verified, Rejected, Suspended, and Expired appends an immutable row to verification_records and audit_logs."
        />

        {error && (
          <ErrorState
            title="Verification queue unavailable"
            message={error.message}
            requestId={error.requestId}
            onRetry={() => void loadQueue()}
          />
        )}

        <div className="grid gap-6 lg:grid-cols-5">
          <Card
            className="lg:col-span-3"
            title="Verification Requests Queue"
            subtitle="Investor KYC & Professional Regulatory Licence Dossiers"
          >
            {isLoading ? (
              <LoadingSkeleton rows={4} />
            ) : items.length === 0 ? (
              <EmptyState
                title="No verification requests in queue"
                description="New Investor KYC and Professional licence submissions appear here automatically for Officer review."
              />
            ) : (
              <div className="divide-y divide-[#E9EEF4]">
                {items.map((item) => (
                  <button
                    key={item.request_id}
                    type="button"
                    onClick={() => setSelected(item)}
                    className={`flex w-full items-center justify-between gap-3 px-3 py-3.5 text-left transition-colors ${
                      selected?.request_id === item.request_id
                        ? "bg-[#E6EEF8]"
                        : "hover:bg-[#F4F7FA]"
                    }`}
                  >
                    <div>
                      <p className="text-sm font-semibold text-[#102B50]">
                        {item.applicant_name}{" "}
                        <span className="font-normal text-xs text-[#526277]">
                          ({item.applicant_email})
                        </span>
                      </p>
                      <p className="mt-0.5 text-xs text-[#526277]">
                        Type: <strong>{item.subject_type}</strong> • Adapter: {item.provider_adapter}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      {item.is_sandbox && <StatusBadge label="SANDBOX" tone="gold" />}
                      <VerificationStatusPill status={item.status} />
                    </div>
                  </button>
                ))}
              </div>
            )}
          </Card>

          <Card
            className="lg:col-span-2"
            title="Officer Review & Decision"
            subtitle="Requires mandatory audit justification"
          >
            {!selected ? (
              <EmptyState
                title="Select a dossier"
                description="Choose an applicant from the queue to inspect submitted evidence and record a verification decision."
              />
            ) : (
              <form onSubmit={handleDecision} className="space-y-4">
                <div className="rounded-[8px] border border-[#D3DCE6] bg-[#F4F7FA] p-3 text-xs">
                  <p className="font-semibold text-[#102B50]">{selected.applicant_name}</p>
                  <pre className="mt-2 overflow-x-auto whitespace-pre-wrap font-mono text-[11px] text-[#253447]">
                    {JSON.stringify(selected.submitted_evidence, null, 2)}
                  </pre>
                </div>

                <SelectInput
                  label="Verification Decision"
                  options={DECISION_OPTIONS}
                  value={decisionStatus}
                  onChange={(e) =>
                    setDecisionStatus(e.target.value as VerificationDecisionStatus)
                  }
                />

                <TextareaInput
                  label="Mandatory Audit & Verification Notes"
                  required
                  rows={3}
                  value={reviewNotes}
                  onChange={(e) => setReviewNotes(e.target.value)}
                  placeholder="Document registry lookup reference, licence seal verification, or rejection reason..."
                />

                <Button type="submit" variant="primary" isLoading={isSaving} className="w-full">
                  Record Audited Decision
                </Button>
              </form>
            )}
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
