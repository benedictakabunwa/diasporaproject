"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  AlertBanner,
  AppShell,
  Button,
  Card,
  ErrorState,
  SelectInput,
  TextInput,
  VerificationStatusPill,
} from "@dph/design-system";
import { createPhase2AuthApi, DphApiClient, DphApiClientError } from "@dph/api-client";

const KYC_NAV = [
  { label: "Portfolio Overview", href: "/" },
  { label: "Identity & Security (Phase 2)", href: "/onboarding/kyc", active: true },
  { label: "Sign In", href: "/auth/login" },
  { label: "Register", href: "/auth/register" },
] as const;

const DOCUMENT_TYPES = [
  { value: "International Passport", label: "International Passport" },
  { value: "National Identification Number (NIN)", label: "Nigerian NIN Slip / Digital ID" },
  { value: "Residence Permit / BRP", label: "Diaspora Residence Permit / Passport Card" },
  { value: "Driver Licence", label: "Government Driver's Licence" },
] as const;

export default function InvestorKycAndSecurityPage() {
  const [docType, setDocType] = useState("International Passport");
  const [docRef, setDocRef] = useState("");
  const [livenessRef, setLivenessRef] = useState("");
  const [kycStatus, setKycStatus] = useState<string>("unsubmitted");
  const [mfaProvisioningKey, setMfaProvisioningKey] = useState<string | null>(null);
  const [mfaCode, setMfaCode] = useState("");
  const [mfaActive, setMfaActive] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<{ message: string; requestId?: string } | null>(null);

  function getClient() {
    return createPhase2AuthApi(
      new DphApiClient({
        baseUrl: process.env.NEXT_PUBLIC_API_BASE_URL,
        getAccessToken: () =>
          typeof window !== "undefined" ? sessionStorage.getItem("dph_access_token") : null,
      })
    );
  }

  async function handleKycSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      const res = await getClient().submitKyc({
        identity_document_type: docType,
        identity_document_reference: docRef,
        liveness_selfie_reference: livenessRef || undefined,
      });
      setKycStatus(res.status);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      } else {
        setError({ message: "Sign in first to submit your KYC verification dossier." });
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleEnrollMfa() {
    setError(null);
    try {
      const res = await getClient().setupMfa();
      setMfaProvisioningKey(res.manual_entry_key);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      } else {
        setError({ message: "Sign in first to enroll TOTP Multi-Factor Authentication." });
      }
    }
  }

  async function handleActivateMfa(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const res = await getClient().activateMfa(mfaCode);
      setMfaActive(res.mfa_enabled);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      }
    }
  }

  return (
    <AppShell
      portal="investor"
      navItems={KYC_NAV}
      headerActions={
        <Link href="/auth/login">
          <Button variant="outline">Account Sign In</Button>
        </Link>
      }
    >
      <div className="space-y-6">
        <AlertBanner
          tone="gold"
          title="Replaceable KYC Adapter (Sandbox Mode Disclosed)"
          message="Submitting identity documents queues a formal case for human Verification Officer review (status: Under Review). DPH never fabricates external bureau approvals when running in sandbox mode."
        />

        {error && (
          <ErrorState
            title="Verification action could not be completed"
            message={error.message}
            requestId={error.requestId}
          />
        )}

        <div className="grid gap-6 lg:grid-cols-2">
          <Card
            title="Investor Identity Verification (KYC)"
            subtitle="Required prior to contract execution and milestone payment authorization"
            action={<VerificationStatusPill status={kycStatus} />}
          >
            <form onSubmit={handleKycSubmit} className="space-y-4">
              <SelectInput
                label="Primary Government Identity Document"
                options={DOCUMENT_TYPES}
                value={docType}
                onChange={(e) => setDocType(e.target.value)}
              />
              <TextInput
                label="Document Number / Vault Reference"
                required
                minLength={4}
                value={docRef}
                onChange={(e) => setDocRef(e.target.value)}
                placeholder="e.g. A10293847"
              />
              <TextInput
                label="Selfie / Liveness Session Reference (Optional in Sandbox)"
                value={livenessRef}
                onChange={(e) => setLivenessRef(e.target.value)}
                placeholder="e.g. liveness_sbx_001"
              />
              <Button type="submit" variant="primary" isLoading={isSubmitting}>
                Submit Identity for Review
              </Button>
            </form>
          </Card>

          <div className="space-y-6">
            <Card
              title="Multi-Factor Authentication (TOTP)"
              subtitle="Protects milestone approvals, contracts, and financial instructions"
              action={
                <VerificationStatusPill status={mfaActive ? "verified" : "unsubmitted"} />
              }
            >
              {mfaActive ? (
                <AlertBanner
                  tone="info"
                  title="Authenticator MFA Active"
                  message="Your account now requires a 6-digit TOTP code at sign-in and for sensitive financial step-up confirmations."
                />
              ) : mfaProvisioningKey ? (
                <form onSubmit={handleActivateMfa} className="space-y-3">
                  <div className="rounded-[8px] border border-[#D3DCE6] bg-[#F4F7FA] p-3 text-xs">
                    <p className="font-semibold text-[#102B50]">Manual Authenticator Secret Key:</p>
                    <p className="mt-1 font-mono text-sm tracking-wider text-[#253447]">
                      {mfaProvisioningKey}
                    </p>
                  </div>
                  <TextInput
                    label="Confirm 6-Digit Authenticator Code"
                    required
                    maxLength={6}
                    value={mfaCode}
                    onChange={(e) => setMfaCode(e.target.value)}
                    placeholder="123456"
                  />
                  <Button type="submit" variant="gold">
                    Activate MFA Protection
                  </Button>
                </form>
              ) : (
                <div className="space-y-3 text-xs text-[#526277]">
                  <p>
                    Pair Google Authenticator, Authy, or 1Password to add a second cryptographic
                    factor to your Diaspora Investor account.
                  </p>
                  <Button variant="outline" onClick={handleEnrollMfa}>
                    Generate Authenticator Key
                  </Button>
                </div>
              )}
            </Card>

            <Card
              title="Family Observer Delegation Policy"
              subtitle="Backend-enforced read-only visibility for trusted relatives"
            >
              <p className="text-xs leading-relaxed text-[#526277]">
                When you invite a <strong>Family Observer</strong> to a project, the backend API
                restricts their session exclusively to read-only progress views. Family Observers
                cannot authorize milestone payments, amend contracts, or alter project ownership.
              </p>
            </Card>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
