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
} from "@dph/design-system";
import {
  createPhase3ProjectsApi,
  DphApiClient,
  DphApiClientError,
  ProfessionalProfileDto,
} from "@dph/api-client";

const MARKETPLACE_NAV = [
  { label: "Portfolio Overview", href: "/" },
  { label: "Projects, Budgets & Contracts", href: "/projects" },
  { label: "Verified Professionals", href: "/professionals", active: true },
  { label: "Identity Verification & MFA", href: "/onboarding/kyc" },
] as const;

const CATEGORY_FILTERS = [
  { value: "", label: "All Verified Disciplines" },
  { value: "property_law", label: "Property & Real Estate Law (NBA)" },
  { value: "land_surveying", label: "Land & Boundary Surveying (SURCON)" },
  { value: "architecture", label: "Architectural Design (ARCON)" },
  { value: "structural_engineering", label: "Structural & Civil Engineering (COREN)" },
  { value: "quantity_surveying", label: "Quantity Surveying & BOQs (NIQS)" },
  { value: "general_contracting", label: "Building & General Contracting (CORBON)" },
  { value: "independent_inspection", label: "Independent Site Inspection" },
] as const;

const STATE_FILTERS = [
  { value: "", label: "All Nigerian States" },
  { value: "LA", label: "Lagos (LA)" },
  { value: "FC", label: "Abuja FCT (FC)" },
  { value: "RI", label: "Rivers (RI)" },
  { value: "OG", label: "Ogun (OG)" },
] as const;

export default function VerifiedProfessionalMarketplacePage() {
  const [category, setCategory] = useState("");
  const [stateCode, setStateCode] = useState("");
  const [professionals, setProfessionals] = useState<ProfessionalProfileDto[]>([]);
  const [selected, setSelected] = useState<ProfessionalProfileDto | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<{ message: string; requestId?: string } | null>(null);

  async function loadDirectory() {
    setIsLoading(true);
    setError(null);
    try {
      const api = createPhase3ProjectsApi(
        new DphApiClient({ baseUrl: process.env.NEXT_PUBLIC_API_BASE_URL })
      );
      const list = await api.browseVerifiedMarketplace({
        countryIso: "NG",
        category: category || undefined,
        stateCode: stateCode || undefined,
      });
      setProfessionals(list);
      setSelected(list[0] ?? null);
    } catch (err) {
      if (err instanceof DphApiClientError) {
        setError({ message: err.message, requestId: err.requestId });
      } else {
        setError({ message: "Start the DPH Backend API (:8000) to browse live verified listings." });
      }
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    void loadDirectory();
  }, [category, stateCode]);

  return (
    <AppShell
      portal="investor"
      navItems={MARKETPLACE_NAV}
      headerActions={
        <Link href="/projects">
          <Button variant="gold">Create Project Request</Button>
        </Link>
      }
    >
      <div className="space-y-6">
        <AlertBanner
          tone="info"
          title="Verified Marketplace Policy — No Unvetted Listings"
          message="This directory exclusively lists professionals whose identity, qualifications, and regulatory licences have been reviewed and approved by a DPH Verification Officer. Verification confirms submitted credentials at review time and does not constitute a guarantee of infallibility."
        />

        <Card title="Filter Verified Specialists (Nigeria)">
          <div className="grid gap-4 sm:grid-cols-2">
            <SelectInput
              label="Service Discipline"
              options={CATEGORY_FILTERS}
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            />
            <SelectInput
              label="State Coverage"
              options={STATE_FILTERS}
              value={stateCode}
              onChange={(e) => setStateCode(e.target.value)}
            />
          </div>
        </Card>

        {error && (
          <ErrorState
            title="Marketplace directory unavailable"
            message={error.message}
            requestId={error.requestId}
            onRetry={() => void loadDirectory()}
          />
        )}

        <div className="grid gap-6 lg:grid-cols-5">
          <Card
            className="lg:col-span-3"
            title={`Verified Professionals (${professionals.length})`}
            subtitle="Officer-confirmed regulatory licences"
          >
            {isLoading ? (
              <LoadingSkeleton rows={3} />
            ) : professionals.length === 0 ? (
              <EmptyState
                title="No verified professionals match current filters"
                description="Once professionals complete onboarding and receive Verification Officer approval, their verified dossiers appear here."
              />
            ) : (
              <div className="space-y-3">
                {professionals.map((prof) => (
                  <button
                    key={prof.profile_id}
                    type="button"
                    onClick={() => setSelected(prof)}
                    className={`flex w-full items-start justify-between gap-3 rounded-[10px] border p-4 text-left transition-colors ${
                      selected?.profile_id === prof.profile_id
                        ? "border-[#102B50] bg-[#E6EEF8]"
                        : "border-[#D3DCE6] hover:bg-[#F4F7FA]"
                    }`}
                  >
                    <div>
                      <p className="text-sm font-semibold text-[#102B50]">
                        {prof.business_name ?? prof.full_name}
                      </p>
                      <p className="mt-0.5 text-xs font-medium text-[#253447]">{prof.headline}</p>
                      <p className="mt-1 text-xs text-[#526277]">
                        {prof.years_of_experience} yrs experience • States:{" "}
                        {prof.service_states.join(", ")}
                      </p>
                    </div>
                    <StatusBadge label="Verified" tone="success" />
                  </button>
                ))}
              </div>
            )}
          </Card>

          <Card
            className="lg:col-span-2"
            title="Professional Dossier"
            subtitle="Regulatory licences & practice details"
          >
            {!selected ? (
              <EmptyState
                title="Select a specialist"
                description="Inspect verified practising licence numbers, CAC registration, and service coverage."
              />
            ) : (
              <div className="space-y-4 text-xs">
                <div>
                  <p className="text-base font-semibold text-[#102B50]">
                    {selected.business_name ?? selected.full_name}
                  </p>
                  {selected.business_registration_number && (
                    <p className="text-[#526277]">
                      CAC Reg: <strong>{selected.business_registration_number}</strong>
                    </p>
                  )}
                </div>
                <p className="leading-relaxed text-[#253447]">{selected.bio}</p>

                <div>
                  <p className="mb-1.5 font-semibold text-[#102B50]">Verified Regulatory Licences</p>
                  <div className="space-y-2">
                    {selected.licences.map((lic) => (
                      <div
                        key={lic.id}
                        className="flex items-center justify-between rounded-[8px] border border-[#D3DCE6] bg-[#F4F7FA] p-2.5"
                      >
                        <span>
                          <strong>{lic.regulatory_body}</strong> — {lic.licence_number}
                        </span>
                        <StatusBadge label={lic.verification_status} tone="success" />
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
