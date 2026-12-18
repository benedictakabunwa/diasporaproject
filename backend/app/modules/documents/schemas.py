"""Pydantic v2 schemas for the Private Document Vault (Section 11)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RegisterDocumentUploadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str | None = None
    category: Literal[
        "identity_document",
        "professional_qualification",
        "property_title_document",
        "survey_document",
        "legal_opinion",
        "architectural_drawing",
        "engineering_drawing",
        "bill_of_quantities",
        "contract",
        "invoice",
        "receipt",
        "inspection_report",
        "project_photograph",
        "project_video",
        "completion_certificate",
        "business_registration_document",
    ]
    title: str = Field(min_length=3, max_length=200)
    access_scope: Literal["private_owner", "project_members", "admin_only"] = "project_members"
    original_filename: str = Field(min_length=3, max_length=200)
    mime_type: str = Field(min_length=5, max_length=100)
    size_bytes: int = Field(gt=0)
    sha256_checksum: str = Field(min_length=64, max_length=64, pattern=r"^[A-Fa-f0-9]{64}$")


class AppendDocumentVersionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original_filename: str = Field(min_length=3, max_length=200)
    mime_type: str = Field(min_length=5, max_length=100)
    size_bytes: int = Field(gt=0)
    sha256_checksum: str = Field(min_length=64, max_length=64, pattern=r"^[A-Fa-f0-9]{64}$")


class AdminVerifyDocumentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verification_status: Literal["under_review", "verified", "rejected"]
    notes: str = Field(min_length=5, max_length=1000)


class DocumentVersionDto(BaseModel):
    version_number: int
    original_filename: str
    mime_type: str
    size_bytes: int
    sha256_checksum: str
    malware_scan_status: str
    malware_scan_provider: str
    is_sandbox_scan: bool
    created_at: str


class DocumentMetadataDto(BaseModel):
    document_id: str
    project_id: str | None
    owner_user_id: str
    category: str
    title: str
    access_scope: str
    current_version_number: int
    verification_status: str
    retention_policy_tag: str
    created_at: str
    versions: list[DocumentVersionDto]


class PresignedDownloadLinkDto(BaseModel):
    document_id: str
    version_number: int
    expiring_download_url: str
    expires_at: str
    expires_in_seconds: int
