"""Replaceable Identity / Liveness KYC verification & Notification dispatch adapters.

CRITICAL REQUIREMENT (Section 6 & 25):
Never pretend an external KYC/liveness or SMS/email provider verified an identity
when operating without a live external integration. All sandbox/stub responses
explicitly carry `is_sandbox = True` and enter `submitted` / `under_review` state
awaiting human Verification Officer sign-off.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.core.config import get_settings
from app.integrations.base import NotificationProviderAdapter, VerificationProviderAdapter
from app.models.identity import VerificationStatus


@dataclass(frozen=True)
class KycSubmissionAssessment:
    provider_name: str
    provider_reference: str
    recommended_status: str
    is_sandbox: bool
    summary_note: str


class SandboxKycVerificationAdapter(VerificationProviderAdapter):
    """Safe development KYC/Liveness adapter that records intake and queues Officer review."""

    @property
    def provider_name(self) -> str:
        return "dph_sandbox_kyc_adapter"

    @property
    def is_sandbox(self) -> bool:
        return True

    async def submit_identity_check(
        self,
        *,
        user_id: uuid.UUID,
        document_type: str,
        document_reference: str,
        liveness_reference: str | None,
    ) -> KycSubmissionAssessment:
        ref = f"sbx_kyc_{uuid.uuid4().hex[:14]}"
        return KycSubmissionAssessment(
            provider_name=self.provider_name,
            provider_reference=ref,
            # Never auto-approves to `verified`
            recommended_status=VerificationStatus.UNDER_REVIEW.value,
            is_sandbox=True,
            summary_note=(
                f"[SANDBOX ADAPTER] Identity dossier ({document_type}) queued for "
                f"human Verification Officer review. No live external bureau queried."
            ),
        )


def get_kyc_adapter() -> SandboxKycVerificationAdapter:
    settings = get_settings()
    if settings.KYC_PROVIDER_MODE in {"sandbox", "manual_review"}:
        return SandboxKycVerificationAdapter()
    raise RuntimeError(
        "External KYC provider mode requested, but no production KYC credentials are configured."
    )


@dataclass
class DispatchedNotification:
    channel: str
    recipient: str
    subject: str
    template: str
    is_sandbox: bool
    dispatched_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class SandboxNotificationOutbox(NotificationProviderAdapter):
    """In-memory / structured development notification adapter for Email, Push & SMS.

    Stores non-secret delivery metadata for test inspection; raw OTP codes are returned
    only in explicit `development` / `test` sandbox responses when configured, never logged.
    """

    def __init__(self) -> None:
        self.events: list[DispatchedNotification] = []

    @property
    def provider_name(self) -> str:
        return "dph_sandbox_notification_adapter"

    @property
    def is_sandbox(self) -> bool:
        return True

    async def send_notification(
        self,
        *,
        channel: str,
        recipient: str,
        subject: str,
        body: str,
    ) -> str:
        ref = f"sbx_notif_{channel}_{uuid.uuid4().hex[:10]}"
        event = DispatchedNotification(
            channel=channel,
            recipient=recipient,
            subject=subject,
            template=body[:120],
            is_sandbox=True,
        )
        self.events.append(event)
        return ref

    async def send_verification_message(
        self, *, channel: str, recipient: str, subject: str, template: str
    ) -> DispatchedNotification:
        event = DispatchedNotification(
            channel=channel,
            recipient=recipient,
            subject=subject,
            template=template,
            is_sandbox=True,
        )
        self.events.append(event)
        return event


notification_outbox = SandboxNotificationOutbox()


def get_notification_adapter() -> NotificationProviderAdapter:
    settings = get_settings()
    if settings.NOTIFICATION_PROVIDER_MODE == "sandbox":
        return notification_outbox
    raise RuntimeError(
        "External notification provider mode requested, but no production provider credentials are configured."
    )
