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

export default function InvestorLoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [mfaChallengeToken, setMfaChallengeToken] = useState<string | null>(null);
  const [totpCode, setTotpCode] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [apiError, setApiError] = useState<{ message: string; requestId?: string } | null>(null);
  const [authenticatedRoles, setAuthenticatedRoles] = useState<string[] | null>(null);

  const api = createPhase2AuthApi(
    new DphApiClient({ baseUrl: process.env.NEXT_PUBLIC_API_BASE_URL })
  );

  async function handlePasswordLogin(e: React.FormEvent) {
    e.preventDefault();
    setApiError(null);
    setIsSubmitting(true);
    try {
      const res = await api.login(email, password);
      if (res.mfa_required && res.mfa_challenge_token) {
        setMfaChallengeToken(res.mfa_challenge_token);
      } else if (res.access_token) {
        sessionStorage.setItem("dph_access_token", res.access_token);
        setAuthenticatedRoles(res.roles);
      }
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setApiError({ message: err.message, requestId: err.requestId });
      } else {
        setApiError({ message: "Unable to connect to the DPH authentication service." });
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleMfaVerify(e: React.FormEvent) {
    e.preventDefault();
    if (!mfaChallengeToken) return;
    setApiError(null);
    setIsSubmitting(true);
    try {
      const res = await api.verifyMfaChallenge(mfaChallengeToken, totpCode);
      if (res.access_token) {
        sessionStorage.setItem("dph_access_token", res.access_token);
        setAuthenticatedRoles(res.roles);
      }
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setApiError({ message: err.message, requestId: err.requestId });
      } else {
        setApiError({ message: "MFA verification failed." });
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#E9EEF4] px-4 py-12">
      <div className="mx-auto max-w-md space-y-6">
        <div className="rounded-[12px] bg-[#102B50] p-6 text-white">
          <DphTempLogo variant="full" surface="dark" />
          <h1 className="mt-4 text-xl font-semibold">Investor Portal Sign In</h1>
          <p className="mt-1 text-xs text-slate-300">
            Protected by Argon2id credentials, brute-force lockout, and TOTP multi-factor security.
          </p>
        </div>

        <Card>
          {authenticatedRoles ? (
            <div className="space-y-4">
              <AlertBanner
                tone="info"
                title="Signed In Successfully"
                message={`Active session established with role(s): ${authenticatedRoles.join(", ")}.`}
              />
              <div className="flex flex-wrap gap-3">
                <Link href="/onboarding/kyc">
                  <Button variant="primary">Identity Verification & Security</Button>
                </Link>
                <Link href="/">
                  <Button variant="outline">Portfolio Dashboard</Button>
                </Link>
              </div>
            </div>
          ) : mfaChallengeToken ? (
            <form onSubmit={handleMfaVerify} className="space-y-4">
              <AlertBanner
                tone="gold"
                title="Multi-Factor Authentication Required"
                message="Enter the 6-digit code from your authenticator app to complete sign-in."
              />
              {apiError && (
                <ErrorState
                  title="MFA verification failed"
                  message={apiError.message}
                  requestId={apiError.requestId}
                />
              )}
              <TextInput
                label="6-Digit Authenticator Code"
                required
                inputMode="numeric"
                maxLength={6}
                value={totpCode}
                onChange={(e) => setTotpCode(e.target.value)}
                placeholder="123456"
              />
              <Button type="submit" variant="primary" isLoading={isSubmitting} className="w-full">
                Verify & Access Portfolio
              </Button>
            </form>
          ) : (
            <form onSubmit={handlePasswordLogin} className="space-y-4">
              {apiError && (
                <ErrorState
                  title="Sign-in failed"
                  message={apiError.message}
                  requestId={apiError.requestId}
                />
              )}
              <TextInput
                label="Email Address"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="investor@example.com"
              />
              <TextInput
                label="Password"
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
              <Button type="submit" variant="primary" isLoading={isSubmitting} className="w-full">
                Sign In
              </Button>
              <div className="flex items-center justify-between pt-2 text-xs">
                <Link href="/auth/register" className="font-semibold text-[#102B50] underline">
                  Create Investor Account
                </Link>
                <Link href="/" className="text-[#526277] hover:text-[#102B50]">
                  Return Home
                </Link>
              </div>
            </form>
          )}
        </Card>
      </div>
    </div>
  );
}
