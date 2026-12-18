"""Structured JSON logging with mandatory PII and credential redaction."""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

REDACTED_VALUE = "[REDACTED]"

SENSITIVE_FIELD_MARKERS = frozenset(
    {
        "password",
        "password_hash",
        "secret",
        "jwt_secret_key",
        "token",
        "access_token",
        "refresh_token",
        "authorization",
        "cookie",
        "mfa_secret",
        "mfa_secret_encrypted",
        "otp",
        "bvn",
        "nin",
        "ssn",
        "passport_number",
        "account_number",
        "bank_account",
        "api_key",
        "private_key",
    }
)


def redact_sensitive_data(payload: Any) -> Any:
    """Recursively redact passwords, tokens, keys, and sensitive PII from log dicts."""
    if isinstance(payload, dict):
        sanitized: dict[str, Any] = {}
        for key, value in payload.items():
            normalized = str(key).lower().strip()
            if normalized in SENSITIVE_FIELD_MARKERS or any(
                marker in normalized
                for marker in ("password", "secret", "token", "api_key", "private_key")
            ):
                sanitized[key] = REDACTED_VALUE
            else:
                sanitized[key] = redact_sensitive_data(value)
        return sanitized
    if isinstance(payload, list):
        return [redact_sensitive_data(item) for item in payload]
    if isinstance(payload, tuple):
        return tuple(redact_sensitive_data(item) for item in payload)
    return payload


class RedactingJsonFormatter(logging.Formatter):
    """Emit structured JSON log entries with automatic secret/PII scrubbing."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for extra_attr in ("request_id", "method", "path", "status_code", "actor_id", "context"):
            if hasattr(record, extra_attr):
                log_entry[extra_attr] = redact_sensitive_data(getattr(record, extra_attr))

        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_entry, default=str)


def configure_logging(level: int = logging.INFO) -> None:
    """Configure root structured logging for the DPH API and background workers."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(RedactingJsonFormatter())

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(level)
