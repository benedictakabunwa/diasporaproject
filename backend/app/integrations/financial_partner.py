"""Abstract Financial Partner Integration Layer, Sandbox Bank Simulator, and HMAC Webhook Verifier.

Regulatory Guardrail (Section 9):
- Diaspora Project Hub NEVER holds customer deposits or operates as an unlicensed escrow/bank.
- `LIVE_PAYMENTS_ENABLED` MUST remain False until licensed bank agreements, legal sign-off,
  security review, and compliance approvals are in place.
- Every simulated transaction explicitly carries `is_sandbox = True` and an unmistakable
  `SBX-BANK-...` reference prefix so simulated events are never mistaken for real bank settlements.
"""

from __future__ import annotations

import hashlib
import hmac
from decimal import Decimal

from fastapi import status

from app.core.config import get_settings
from app.core.exceptions import DPHAppException
from app.integrations.base import FinancialPartnerAdapter, PartnerPaymentResult


class SandboxFinancialPartnerAdapter(FinancialPartnerAdapter):
    """Deterministic, clearly-labelled Sandbox Licensed Bank Partner simulator."""

    @property
    def provider_name(self) -> str:
        return "dph_sandbox_partner_bank"

    @property
    def is_sandbox(self) -> bool:
        return True

    async def submit_payment_instruction(
        self,
        *,
        idempotency_key: str,
        instruction_id: str,
        amount: Decimal,
        currency_code: str,
        beneficiary_reference: str,
    ) -> PartnerPaymentResult:
        digest = hashlib.sha256(f"{idempotency_key}:{instruction_id}".encode("utf-8")).hexdigest()[:12]
        partner_ref = f"SBX-BANK-{currency_code.upper()}-{digest.upper()}"
        return PartnerPaymentResult(
            provider_name=self.provider_name,
            partner_reference=partner_ref,
            status="accepted_for_settlement",
            amount=amount,
            currency_code=currency_code.upper(),
            is_sandbox=True,
        )


def get_financial_partner_adapter() -> FinancialPartnerAdapter:
    """Resolve configured financial partner adapter while enforcing the live-payments killswitch."""
    settings = get_settings()
    if settings.PAYMENT_PROVIDER_MODE == "licensed_partner":
        if not settings.LIVE_PAYMENTS_ENABLED:
            raise DPHAppException(
                code="LIVE_PAYMENTS_DISABLED_BY_REGULATORY_GUARDRAIL",
                message=(
                    "Live financial partner integration is disabled pending licensed banking "
                    "agreements, legal approvals, and security sign-off."
                ),
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        raise DPHAppException(
            code="LICENSED_PARTNER_CREDENTIALS_NOT_CONFIGURED",
            message="No production licensed bank API credentials are configured.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    return SandboxFinancialPartnerAdapter()


def _webhook_signing_secret() -> bytes:
    settings = get_settings()
    return hashlib.sha256(f"dph-webhook:{settings.JWT_SECRET_KEY}".encode("utf-8")).digest()


def compute_partner_webhook_signature(raw_body: bytes) -> str:
    """Compute hex HMAC-SHA256 signature for partner webhook verification."""
    return hmac.new(_webhook_signing_secret(), raw_body, hashlib.sha256).hexdigest()


def verify_partner_webhook_signature(raw_body: bytes, provided_signature: str | None) -> bool:
    """Constant-time verification of `X-DPH-Partner-Signature` header."""
    if not provided_signature:
        return False
    expected = compute_partner_webhook_signature(raw_body)
    return hmac.compare_digest(expected, provided_signature.strip().lower())
