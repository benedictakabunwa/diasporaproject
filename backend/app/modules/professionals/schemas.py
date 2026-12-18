"""Pydantic v2 schemas for Professional Onboarding, Qualifications, Licences, and Directory."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class PortfolioEntryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_title: str = Field(min_length=2, max_length=160)
    location: str = Field(min_length=2, max_length=120)
    completion_year: int = Field(ge=1980, le=2100)
    summary: str = Field(min_length=5, max_length=1000)
    evidence_document_reference: str | None = Field(default=None, max_length=160)


class ReferenceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contact_name: str = Field(min_length=2, max_length=120)
    organisation_or_relationship: str = Field(min_length=2, max_length=120)
    contact_email_or_phone: str = Field(min_length=5, max_length=120)


class QualificationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    institution: str = Field(min_length=2, max_length=180)
    qualification_title: str = Field(min_length=2, max_length=180)
    graduation_year: int | None = Field(default=None, ge=1960, le=2100)
    document_reference: str | None = Field(default=None, max_length=160)


class LicenceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    regulatory_body: str = Field(
        min_length=2,
        max_length=80,
        description="e.g. NBA, SURCON, ARCON, COREN, NIQS, CORBON",
    )
    association_name: str | None = Field(default=None, max_length=160)
    licence_number: str = Field(min_length=2, max_length=100)
    issued_date: date | None = None
    expiry_date: date | None = None
    document_reference: str | None = Field(default=None, max_length=160)


class ProfessionalOnboardingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_name: str | None = Field(default=None, max_length=180)
    business_registration_number: str | None = Field(default=None, max_length=80)
    headline: str = Field(min_length=4, max_length=180)
    bio: str = Field(min_length=10, max_length=3000)
    years_of_experience: int = Field(ge=0, le=70)
    service_country_iso: str = Field(default="NG", min_length=2, max_length=2)
    service_states: list[str] = Field(min_length=1)
    service_categories: list[str] = Field(min_length=1)
    qualifications: list[QualificationInput] = Field(default_factory=list)
    licences: list[LicenceInput] = Field(default_factory=list)
    portfolio_entries: list[PortfolioEntryInput] = Field(default_factory=list)
    professional_references: list[ReferenceInput] = Field(default_factory=list)


class ProfessionalLicenceDto(BaseModel):
    id: str
    regulatory_body: str
    association_name: str | None
    licence_number: str
    expiry_date: str | None
    verification_status: str


class ProfessionalQualificationDto(BaseModel):
    id: str
    institution: str
    qualification_title: str
    graduation_year: int | None


class ProfessionalProfileResponse(BaseModel):
    profile_id: str
    user_id: str
    full_name: str
    business_name: str | None
    business_registration_number: str | None
    headline: str
    bio: str
    years_of_experience: int
    service_country_iso: str
    service_states: list[str]
    service_categories: list[str]
    verification_status: str
    is_verified_badge_active: bool
    verified_at: str | None
    qualifications: list[ProfessionalQualificationDto]
    licences: list[ProfessionalLicenceDto]
    verification_request_id: str | None = None


class ProfessionalCategoryDto(BaseModel):
    slug: str
    name: str
    requires_regulatory_licence: bool
