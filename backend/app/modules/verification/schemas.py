"""Pydantic v2 schemas for Admin / Verification Officer review workflows."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class AdminVerificationDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision_status: Literal[
        "under_review",
        "verified",
        "rejected",
        "suspended",
        "expired",
    ]
    review_notes: str = Field(
        min_length=5,
        max_length=2000,
        description="Mandatory audit justification recorded in verification_records and audit_logs.",
    )


class AdminVerificationQueueItemDto(BaseModel):
    request_id: str
    user_id: str
    applicant_email: str
    applicant_name: str
    subject_type: str
    subject_id: str
    status: str
    provider_adapter: str
    is_sandbox: bool
    submitted_evidence: dict[str, Any]
    review_notes: str | None
    reviewed_by_user_id: str | None
    reviewed_at: str | None
    created_at: str
