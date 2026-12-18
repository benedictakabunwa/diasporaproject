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
  TextareaInput,
  TextInput,
  VerificationStatusPill,
} from "@dph/design-system";
import { createPhase2AuthApi, DphApiClient, DphApiClientError } from "@dph/api-client";

const CREDENTIAL_NAV = [
  { label: "Operations Workspace", href: "/" },
  { label: "Credentials & Licences", href: "/onboarding/credentials", active: true },
  { label: "Sign In", href: "/auth/login" },
  { label: "Register", href: "/auth/register" },
] as const;

const NIGERIA_LICENSING_BODIES = [
  { value: "COREN", label: "COREN — Council for the Regulation of Engineering in Nigeria" },
  { value: "ARCON", label: "ARCON — Architects Registration Council of Nigeria" },
  { value: "NIQS", label: "NIQS — Nigerian Institute of Quantity Surveyors" },
  { value: "NBA", label: "NBA — Nigerian Bar Association (Property Lawyer)" },
  { value: "SURCON", label: "SURCON — Surveyors Council of Nigeria" },
  { value: "CORBON", label: "CORBON — Council of Registered Builders of Nigeria" },
] as const;

export default function ProfessionalCredentialsOnboardingPage() {
  const [businessName, setBusinessName] = useState("");
  const [cacNumber, setCacNumber] = useState("");
  const [headline, setHeadline] = useState("");
  const [bio, setBio] = useState("");
  const [yearsExp, setYearsExp] = useState("8");
  const [regulatoryBody, setRegulatoryBody] = useState("COREN");
  const [licenceNumber, setLicenceNumber] = useState("");
  const [institution, setInstitution] = useState("");
  const [degreeTitle, setDegreeTitle] = useState("");
  const [verificationStatus, setVerificationStatus] = useState("unsubmitted");
  const [badgeActive, setBadgeActive] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<{ message: string; requestId?: string } | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      const api = createPhase2AuthApi(
        new DphApiClient({
          baseUrl: process.env.NEXT_PUBLIC_API_BASE_URL,
          getAccessToken: () =>
            typeof window !== "undefined"
              ? sessionStorage.getItem("dph_prof_access_token")
              : null,
        })
      );
      const res = await api.submitProfessionalOnboarding({
        business_name: businessName || undefined,
        business_registration_number: cacNumber || undefined,
        headline,
        bio,
        years_of_experience: Number(yearsExp) || 0,
        service_country_iso: "NG",
        service_states: ["LA", "FC"],
        service_categories: ["structural_engineering"],
        qualifications: institution
          ? [{ institution, qualification_title: degreeTitle || "Professional Degree" }]
          : [],
        licences: [{ regulatory_body: regulatoryBody, licence_number: licenceNumber }],
      });
      setVerificationStatus(res.verification_status);
      setBadgeActive(res.is_verified_badge_active);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      } else {
        setError({ message: "Please sign in as a Professional first before submitting credentials." });
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <AppShell
      portal="professional"
      navItems={CREDENTIAL_NAV}
      headerActions={
        <Link href="/auth/login">
          <Button variant="outline">Professional Sign In</Button>
        </Link>
      }
    >
      <div className="space-y-6">
        <AlertBanner
          tone="warning"
          title="Strict Verification Rule: Document Submission Sets Status to 'Submitted' Only"
          message={`Current Verified Badge: ${
            badgeActive ? "ACTIVE" : "INACTIVE"
          }. You will appear in the Investor Marketplace only after a DPH Verification Officer independently validates your practising licence and CAC records.`}
        />

        {error && (
          <ErrorState
            title="Credential submission error"
            message={error.message}
            requestId={error.requestId}
          />
        )}

        <Card
          title="Professional Credential, Licence & CAC Dossier"
          subtitle="Nigeria Initial Market Vetting (NBA • SURCON • ARCON • COREN • NIQS • CORBON)"
          action={<VerificationStatusPill status={verificationStatus} />}
        >
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <TextInput
                label="Practice / Company Name"
                value={businessName}
                onChange={(e) => setBusinessName(e.target.value)}
                placeholder="Bello Structural Partners Ltd"
              />
              <TextInput
                label="CAC Registration Number (RC / BN)"
                value={cacNumber}
                onChange={(e) => setCacNumber(e.target.value)}
                placeholder="RC-1948201"
              />
            </div>

            <div className="grid gap-4 sm:grid-cols-3">
              <div className="sm:col-span-2">
                <TextInput
                  label="Professional Headline"
                  required
                  minLength={4}
                  value={headline}
                  onChange={(e) => setHeadline(e.target.value)}
                  placeholder="COREN Registered Structural Engineer & Project Supervisor"
                />
              </div>
              <TextInput
                label="Years of Experience"
                type="number"
                min={0}
                max={70}
                required
                value={yearsExp}
                onChange={(e) => setYearsExp(e.target.value)}
              />
            </div>

            <TextareaInput
              label="Practice Summary & Track Record"
              required
              rows={3}
              value={bio}
              onChange={(e) => setBio(e.target.value)}
              placeholder="Detail your residential construction, property due diligence, or independent inspection experience..."
            />

            <div className="grid gap-4 sm:grid-cols-2">
              <SelectInput
                label="Primary Regulatory Body"
                options={NIGERIA_LICENSING_BODIES}
                value={regulatoryBody}
                onChange={(e) => setRegulatoryBody(e.target.value)}
              />
              <TextInput
                label="Practising Licence / Seal Number"
                required
                value={licenceNumber}
                onChange={(e) => setLicenceNumber(e.target.value)}
                placeholder="e.g. R.44821 / SCN-0921"
              />
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <TextInput
                label="Academic Institution"
                value={institution}
                onChange={(e) => setInstitution(e.target.value)}
                placeholder="University of Lagos"
              />
              <TextInput
                label="Qualification Title"
                value={degreeTitle}
                onChange={(e) => setDegreeTitle(e.target.value)}
                placeholder="B.Sc. Civil & Structural Engineering"
              />
            </div>

            <Button type="submit" variant="primary" isLoading={isSubmitting}>
              Submit Dossier for Officer Verification
            </Button>
          </form>
        </Card>
      </div>
    </AppShell>
  );
}
