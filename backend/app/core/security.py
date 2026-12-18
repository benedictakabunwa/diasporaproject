"""Cryptographic utilities: Argon2id password hashing, JWT tokens, TOTP MFA, SHA-256 OTP hashing."""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

import jwt
import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.config import get_settings

# OWASP-aligned Argon2id parameters
_password_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,  # 64 MiB
    parallelism=2,
    hash_len=32,
    salt_len=16,
)

TokenType = Literal["access", "mfa_challenge", "step_up"]

PASSWORD_MIN_LENGTH = 12


def validate_password_strength(password: str) -> None:
    """Enforce OWASP ASVS password strength requirements."""
    if len(password) < PASSWORD_MIN_LENGTH:
        raise ValueError(f"Password must be at least {PASSWORD_MIN_LENGTH} characters long.")
    if not re.search(r"[A-Z]", password):
        raise ValueError("Password must contain at least one uppercase letter.")
    if not re.search(r"[a-z]", password):
        raise ValueError("Password must contain at least one lowercase letter.")
    if not re.search(r"\d", password):
        raise ValueError("Password must contain at least one digit.")
    if not re.search(r"[^A-Za-z0-9]", password):
        raise ValueError("Password must contain at least one special character.")


def hash_password(plain_password: str) -> str:
    """Hash password using Argon2id."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Constant-time Argon2id password verification."""
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def hash_opaque_token(raw_token: str) -> str:
    """Return hex SHA-256 digest for storing refresh tokens and OTPs safely."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_opaque_refresh_token() -> str:
    """Generate 48-byte URL-safe cryptographically random refresh token."""
    return secrets.token_urlsafe(48)


def generate_numeric_otp(digits: int = 6) -> str:
    """Generate cryptographically random numeric OTP code (e.g. 6-digit SMS/Email code)."""
    upper = 10**digits
    return f"{secrets.randbelow(upper):0{digits}d}"


def create_signed_jwt(
    *,
    subject_user_id: uuid.UUID,
    roles: list[str],
    token_type: TokenType = "access",
    expires_minutes: int | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Issue a short-lived signed JWT (`access`, `mfa_challenge`, or `step_up`)."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    ttl_minutes = expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES
    payload: dict[str, Any] = {
        "sub": str(subject_user_id),
        "roles": roles,
        "typ": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ttl_minutes)).timestamp()),
        "jti": uuid.uuid4().hex,
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_signed_jwt(token: str, *, expected_type: TokenType = "access") -> dict[str, Any]:
    """Decode and validate JWT signature, expiration, and token purpose (`typ`)."""
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
    )
    if payload.get("typ") != expected_type:
        raise jwt.InvalidTokenError(f"Expected token type '{expected_type}', got '{payload.get('typ')}'.")
    return payload


def generate_totp_secret() -> str:
    """Generate RFC 6238 Base32 TOTP secret."""
    return pyotp.random_base32()


def build_totp_provisioning_uri(secret: str, email: str) -> str:
    """Build `otpauth://` provisioning URI for authenticator apps."""
    return pyotp.totp.TOTP(secret).provisioning_uri(
        name=email, issuer_name="Diaspora Project Hub (DPH)"
    )


def verify_totp_code(secret: str, code: str) -> bool:
    """Verify 6-digit TOTP code allowing +/- 1 30-second clock drift window."""
    cleaned = code.strip().replace(" ", "")
    if not cleaned.isdigit() or len(cleaned) != 6:
        return False
    return bool(pyotp.TOTP(secret).verify(cleaned, valid_window=1))


def encrypt_mfa_secret(raw_secret: str) -> str:
    """Encrypt TOTP secret using an HMAC-derived stream key from JWT_SECRET_KEY.

    In AWS production (Phase 9), KMS envelope encryption wraps the master secret.
    """
    settings = get_settings()
    key = hashlib.sha256(settings.JWT_SECRET_KEY.encode("utf-8")).digest()
    nonce = secrets.token_bytes(16)
    keystream = hashlib.pbkdf2_hmac("sha256", key, nonce, 10_000, dklen=len(raw_secret))
    cipher = bytes(a ^ b for a, b in zip(raw_secret.encode("utf-8"), keystream))
    mac = hmac.new(key, nonce + cipher, hashlib.sha256).digest()[:16]
    return base64.urlsafe_b64encode(nonce + mac + cipher).decode("ascii")


def decrypt_mfa_secret(encrypted_blob: str) -> str:
    """Authenticate and decrypt stored TOTP secret."""
    settings = get_settings()
    key = hashlib.sha256(settings.JWT_SECRET_KEY.encode("utf-8")).digest()
    raw = base64.urlsafe_b64decode(encrypted_blob.encode("ascii"))
    nonce, mac, cipher = raw[:16], raw[16:32], raw[32:]
    expected_mac = hmac.new(key, nonce + cipher, hashlib.sha256).digest()[:16]
    if not hmac.compare_digest(mac, expected_mac):
        raise ValueError("Corrupted or tampered MFA secret.")
    keystream = hashlib.pbkdf2_hmac("sha256", key, nonce, 10_000, dklen=len(cipher))
    plain = bytes(a ^ b for a, b in zip(cipher, keystream))
    return plain.decode("utf-8")
