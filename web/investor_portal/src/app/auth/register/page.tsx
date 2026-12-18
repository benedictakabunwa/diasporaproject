"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  AlertBanner,
  Button,
  Card,
  DphTempLogo,
  ErrorState,
  SelectInput,
  TextInput,
} from "@dph/design-system";
import { createPhase2AuthApi, DphApiClient, DphApiClientError } from "@dph/api-client";

const RESIDENCE_COUNTRIES = [
  { value: "GB", label: "United Kingdom (GB)" },
  { value: "US", label: "United States (US)" },
  { value: "CA", label: "Canada (CA)" },
  { value: "IE", label: "Ireland (IE)" },
  { value: "DE", label: "Germany (DE)" },
  { value: "AE", label: "United Arab Emirates (AE)" },
  { value: "ZA", label: "South Africa (ZA)" },
  { value: "NG", label: "Nigeria (NG)" },
] as const;

const NATIONALITIES = [
  { value: "NG", label: "Nigerian (NG)" },
  { value: "GH", label: "Ghanaian (GH)" },
  { value: "KE", label: "Kenyan (KE)" },
  { value: "ZA", label: "South African (ZA)" },
] as const;

export default function InvestorRegisterPage() {
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [residenceIso, setResidenceIso] = useState("GB");
  const [nationalityIso, setNationalityIso] = useState("NG");
  const [password, setPassword] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [apiError, setApiError] = useState<{ message: string; requestId?: string } | null>(null);
  const [registeredEmail, setRegisteredEmail] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setApiError(null);
    setIsSubmitting(true);
    try {
      const api = createPhase2AuthApi(
        new DphApiClient({ baseUrl: process.env.NEXT_PUBLIC_API_BASE_URL })
      );
      const res = await api.register({
        first_name: firstName,
        last_name: lastName,
        email,
        phone_number: phone || undefined,
        country_of_residence_iso: residenceIso,
        nationality_iso: nationalityIso,
        password,
        account_type: "investor",
      });
      setRegisteredEmail(res.email);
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
    <div className="min-h-screen bg-[#E9EEF4] px-4 py-10">
      <div className="mx-auto max-w-xl space-y-6">
        <div className="rounded-[12px] bg-[#102B50] p-6 text-white">
          <DphTempLogo variant="full" surface="dark" />
          <h1 className="mt-4 text-xl font-semibold">Create Diaspora Investor Account</h1>
          <p className="mt-1 text-xs text-slate-300">
            Initiate, verify, and control legitimate property and construction projects in your home
            country.
          </p>
        </div>

        <Card>
          {registeredEmail ? (
            <div className="space-y-4">
              <AlertBanner
                tone="gold"
                title="Account Created — Proceed to Sign In & Verify Identity"
                message={`Verification codes have been dispatched to ${registeredEmail}. Sign in to confirm your email/phone OTPs, enable MFA, and submit identity KYC.`}
              />
              <div className="flex items-center gap-3">
                <Link href="/auth/login">
                  <Button variant="primary">Continue to Sign In</Button>
                </Link>
                <Link href="/">
                  <Button variant="outline">Back to Dashboard</Button>
                </Link>
              </div>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              {apiError && (
                <ErrorState
                  title="Registration could not be completed"
                  message={apiError.message}
                  requestId={apiError.requestId}
                />
              )}

              <div className="grid gap-4 sm:grid-cols-2">
                <TextInput
                  label="First Name"
                  required
                  value={firstName}
                  onChange={(e) => setFirstName(e.target.value)}
                  placeholder="Ada"
                />
                <TextInput
                  label="Last Name"
                  required
                  value={lastName}
                  onChange={(e) => setLastName(e.target.value)}
                  placeholder="Obi"
                />
              </div>

              <TextInput
                label="Email Address"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="ada.obi@example.com"
              />

              <TextInput
                label="Mobile Phone Number (E.164)"
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="+447700900123"
                hint="Used for SMS verification and critical milestone alerts."
              />

              <div className="grid gap-4 sm:grid-cols-2">
                <SelectInput
                  label="Country of Residence"
                  options={RESIDENCE_COUNTRIES}
                  value={residenceIso}
                  onChange={(e) => setResidenceIso(e.target.value)}
                />
                <SelectInput
                  label="Nationality"
                  options={NATIONALITIES}
                  value={nationalityIso}
                  onChange={(e) => setNationalityIso(e.target.value)}
                />
              </div>

              <TextInput
                label="Password"
                type="password"
                required
                minLength={12}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                hint="Minimum 12 characters including uppercase, lowercase, number, and special character."
              />

              <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
                <Link href="/auth/login" className="text-xs font-semibold text-[#102B50] underline">
                  Already have an account? Sign in
                </Link>
                <Button type="submit" variant="primary" isLoading={isSubmitting}>
                  Create Investor Account
                </Button>
              </div>
            </form>
          )}
        </Card>
      </div>
    </div>
  );
}
