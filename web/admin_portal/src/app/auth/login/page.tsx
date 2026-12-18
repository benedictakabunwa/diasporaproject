"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  AlertBanner,
  Button,
  Card,
  DphTempLogo,
  ErrorState,
  TextInput,
} from "@dph/design-system";
import { createPhase2AuthApi, DphApiClient, DphApiClientError } from "@dph/api-client";

export default function AdminLoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [challengeToken, setChallengeToken] = useState<string | null>(null);
  const [totpCode, setTotpCode] = useState("");
  const [signedInRoles, setSignedInRoles] = useState<string[] | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [apiError, setApiError] = useState<{ message: string; requestId?: string } | null>(null);

  const api = createPhase2AuthApi(
    new DphApiClient({ baseUrl: process.env.NEXT_PUBLIC_API_BASE_URL })
  );

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault();
    setApiError(null);
    setIsSubmitting(true);
    try {
      const res = await api.login(email, password);
      if (res.mfa_required && res.mfa_challenge_token) {
        setChallengeToken(res.mfa_challenge_token);
      } else if (res.access_token) {
        sessionStorage.setItem("dph_admin_access_token", res.access_token);
        setSignedInRoles(res.roles);
      }
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setApiError({ message: err.message, requestId: err.requestId });
      } else {
        setApiError({ message: "Unable to connect to DPH Governance Auth API." });
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleMfa(e: React.FormEvent) {
    e.preventDefault();
    if (!challengeToken) return;
    setApiError(null);
    setIsSubmitting(true);
    try {
      const res = await api.verifyMfaChallenge(challengeToken, totpCode);
      if (res.access_token) {
        sessionStorage.setItem("dph_admin_access_token", res.access_token);
        setSignedInRoles(res.roles);
      }
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setApiError({ message: err.message, requestId: err.requestId });
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#E9EEF4] px-4 py-12">
      <div className="mx-auto max-w-md space-y-6">
        <div className="rounded-[12px] bg-[#0A1C36] p-6 text-white">
          <DphTempLogo variant="full" surface="dark" />
          <h1 className="mt-4 text-xl font-semibold">Administration & Compliance Sign In</h1>
          <p className="mt-1 text-xs text-slate-300">
            All administrative actions are RBAC-enforced and recorded in append-only audit logs.
          </p>
        </div>

        <Card>
          {signedInRoles ? (
            <div className="space-y-4">
              <AlertBanner
                tone="info"
                title="Governance Session Active"
                message={`Authenticated roles: ${signedInRoles.join(", ")}.`}
              />
              <div className="flex gap-3">
                <Link href="/verifications">
                  <Button variant="primary">Open Verification Queue</Button>
                </Link>
                <Link href="/">
                  <Button variant="outline">Command Centre</Button>
                </Link>
              </div>
            </div>
          ) : challengeToken ? (
            <form onSubmit={handleMfa} className="space-y-4">
              <TextInput
                label="6-Digit Officer Authenticator Code"
                required
                maxLength={6}
                value={totpCode}
                onChange={(e) => setTotpCode(e.target.value)}
              />
              <Button type="submit" variant="primary" isLoading={isSubmitting} className="w-full">
                Verify MFA
              </Button>
            </form>
          ) : (
            <form onSubmit={handleLogin} className="space-y-4">
              {apiError && (
                <ErrorState
                  title="Authentication failed"
                  message={apiError.message}
                  requestId={apiError.requestId}
                />
              )}
              <TextInput
                label="Staff Email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="officer@dph.example"
              />
              <TextInput
                label="Password"
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
              <Button type="submit" variant="primary" isLoading={isSubmitting} className="w-full">
                Sign In to Command Centre
              </Button>
            </form>
          )}
        </Card>
      </div>
    </div>
  );
}
