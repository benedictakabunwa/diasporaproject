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

export default function ProfessionalLoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [signedIn, setSignedIn] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [apiError, setApiError] = useState<{ message: string; requestId?: string } | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setApiError(null);
    setIsSubmitting(true);
    try {
      const api = createPhase2AuthApi(
        new DphApiClient({ baseUrl: process.env.NEXT_PUBLIC_API_BASE_URL })
      );
      const res = await api.login(email, password);
      if (res.access_token) {
        sessionStorage.setItem("dph_prof_access_token", res.access_token);
        setSignedIn(true);
      }
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setApiError({ message: err.message, requestId: err.requestId });
      } else {
        setApiError({ message: "Unable to reach the DPH authentication service." });
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#E9EEF4] px-4 py-12">
      <div className="mx-auto max-w-md space-y-6">
        <div className="rounded-[12px] bg-[#0F2442] p-6 text-white">
          <DphTempLogo variant="full" surface="dark" />
          <h1 className="mt-4 text-xl font-semibold">Professional & PM Sign In</h1>
          <p className="mt-1 text-xs text-slate-300">
            Access RFPs, Bills of Quantities, milestone submissions, and inspection workspaces.
          </p>
        </div>

        <Card>
          {signedIn ? (
            <div className="space-y-4">
              <AlertBanner
                tone="info"
                title="Professional Session Active"
                message="Proceed to submit or track your regulatory licences and verification status."
              />
              <div className="flex gap-3">
                <Link href="/onboarding/credentials">
                  <Button variant="primary">Credential & Licence Dossier</Button>
                </Link>
                <Link href="/">
                  <Button variant="outline">Workspace Home</Button>
                </Link>
              </div>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              {apiError && (
                <ErrorState
                  title="Sign-in failed"
                  message={apiError.message}
                  requestId={apiError.requestId}
                />
              )}
              <TextInput
                label="Professional Email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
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
              <div className="flex justify-between pt-2 text-xs">
                <Link href="/auth/register" className="font-semibold text-[#102B50] underline">
                  Register as a Professional
                </Link>
                <Link href="/" className="text-[#526277]">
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
