"""Replaceable external service adapter contracts for Diaspora Project Hub.

Every external provider (Banking/Escrow Partner, KYC/Identity, Private Document Vault,
Notifications, and Advisory AI) sits behind an explicit abstract contract.
Sandbox/development stubs MUST self-identify via `is_sandbox = True` so simulated
outcomes are never misrepresented as real bank transfers or regulatory verifications.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class PartnerPaymentResult:
    """Immutable response envelope from a financial partner adapter."""

    provider_name: str
    partner_reference: str
    status: str
    amount: Decimal
    currency_code: str
    is_sandbox: bool


class FinancialPartnerAdapter(ABC):
    """Abstract integration boundary for licensed banking/escrow partners."""

    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @property
    @abstractmethod
    def is_sandbox(self) -> bool: ...

    @abstractmethod
    async def submit_payment_instruction(
        self,
        *,
        idempotency_key: str,
        instruction_id: str,
        amount: Decimal,
        currency_code: str,
        beneficiary_reference: str,
    ) -> PartnerPaymentResult: ...


class VerificationProviderAdapter(ABC):
    """Abstract integration boundary for KYC, liveness, and registry verification."""

    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @property
    @abstractmethod
    def is_sandbox(self) -> bool: ...


class PrivateStorageAdapter(ABC):
    """Abstract integration boundary for private, expiring-URL document storage."""

    @abstractmethod
    async def generate_presigned_download_url(
        self, *, storage_key: str, expires_in_seconds: int
    ) -> str: ...


class NotificationProviderAdapter(ABC):
    """Abstract integration boundary for Email, Push, and SMS notification delivery."""

    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @property
    @abstractmethod
    def is_sandbox(self) -> bool: ...

    @abstractmethod
    async def send_notification(
        self,
        *,
        channel: str,
        recipient: str,
        subject: str,
        body: str,
    ) -> str: ...
