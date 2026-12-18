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

const CAPABILITY_OPTIONS = [
  { slug: "architect", label: "Architect (ARCON)" },
  { slug: "engineer", label: "Structural / Civil / MEP Engineer (COREN)" },
  { slug: "quantity_surveyor", label: "Quantity Surveyor (NIQS)" },
  { slug: "contractor", label: "Builder / General Contractor (CORBON)" },
  { slug: "property_lawyer", label: "Property & Real Estate Lawyer (NBA)" },
  { slug: "land_surveyor", label: "Licensed Land Surveyor (SURCON)" },
  { slug: "project_manager", label: "Project Manager" },
  { slug: "independent_inspector", label: "Independent Site Inspector" },
] as const;

export default function ProfessionalRegisterPage() {
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [selectedRoles, setSelectedRoles] = useState<string[]>(["engineer"]);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [apiError, setApiError] = useState<{ message: string; requestId?: string } | null>(null);
  const [created, setCreated] = useState(false);

  function toggleRole(slug: string) {
    setSelectedRoles((prev) =>
      prev.includes(slug) ? prev.filter((r) => r !== slug) : [...prev, slug]
    );
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setApiError(null);
    setIsSubmitting(true);
    try {
      const api = createPhase2AuthApi(
        new DphApiClient({ baseUrl: process.env.NEXT_PUBLIC_API_BASE_URL })
      );
      await api.register({
        first_name: firstName,
        last_name: lastName,
        email,
        phone_number: phone || undefined,
        country_of_residence_iso: "NG",
        nationality_iso: "NG",
        password,
        account_type: "professional",
        professional_capabilities: selectedRoles,
      });
      setCreated(true);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setApiError({ message: err.message, requestId: err.requestId });
      } else {
        setApiError({ message: "Unable to connect to the DPH authentication API." });
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#E9EEF4] px-4 py-10">
      <div className="mx-auto max-w-2xl space-y-6">
        <div className="rounded-[12px] bg-[#0F2442] p-6 text-white">
          <DphTempLogo variant="full" surface="dark" />
          <h1 className="mt-4 text-xl font-semibold">Professional & Service Provider Registration</h1>
          <p className="mt-1 text-xs text-slate-300">
            Select your practising capabilities and submit regulatory credentials for Verification
            Officer review.
          </p>
        </div>

        <Card>
          {created ? (
            <div className="space-y-4">
              <AlertBanner
                tone="warning"
                title="Account Registered — Complete Credential & Licence Vetting Next"
                message="Your account is active, but your Verified badge remains off until you submit your licences and a DPH Verification Officer approves your dossier."
              />
              <Link href="/auth/login">
                <Button variant="primary">Sign In to Upload Credentials</Button>
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              {apiError && (
                <ErrorState
                  title="Registration error"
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
                />
                <TextInput
                  label="Last Name"
                  required
                  value={lastName}
                  onChange={(e) => setLastName(e.target.value)}
                />
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <TextInput
                  label="Professional Email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
                <TextInput
                  label="Nigerian Phone (+234)"
                  type="tel"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="+2348030000000"
                />
              </div>

              <div>
                <p className="mb-2 text-xs font-semibold text-[#253447]">
                  Professional Capabilities (Multi-Discipline Supported)
                </p>
                <div className="grid gap-2 sm:grid-cols-2">
                  {CAPABILITY_OPTIONS.map((cap) => {
                    const checked = selectedRoles.includes(cap.slug);
                    return (
                      <label
                        key={cap.slug}
                        className={`flex cursor-pointer items-center gap-2.5 rounded-[8px] border p-2.5 text-xs ${
                          checked
                            ? "border-[#102B50] bg-[#E6EEF8] font-semibold text-[#102B50]"
                            : "border-[#D3DCE6] bg-white text-[#253447]"
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleRole(cap.slug)}
                        />
                        <span>{cap.label}</span>
                      </label>
                    );
                  })}
                </div>
              </div>

              <TextInput
                label="Password"
                type="password"
                required
                minLength={12}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                hint="Minimum 12 characters with uppercase, lowercase, digit, and special character."
              />

              <div className="flex items-center justify-between pt-2">
                <Link href="/auth/login" className="text-xs font-semibold text-[#102B50] underline">
                  Already registered? Sign in
                </Link>
                <Button type="submit" variant="primary" isLoading={isSubmitting}>
                  Register Professional Account
                </Button>
              </div>
            </form>
          )}
        </Card>
      </div>
    </div>
  );
}
