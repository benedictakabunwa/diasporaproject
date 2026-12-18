# Structured Logging & Monitoring Baseline (Phase 1)

## Mandatory Observability Controls
1. **Correlation Tracing:** Every HTTP request and response carries `X-Request-ID` (`req_...`), propagated into structured JSON logs and `audit_logs`.
2. **PII & Secret Redaction:** `app.core.logging.RedactingJsonFormatter` automatically scrubs `password`, `token`, `secret`, `authorization`, `mfa_secret`, `bvn`, `nin`, `passport_number`, `account_number`, and `api_key` before writing to stdout.
3. **Health Probes:**
   - Liveness: `GET /api/v1/health`
   - Readiness: `GET /api/v1/health/ready` (verifies PostgreSQL 18 and Redis connectivity + reports `live_payments_enabled` state).
4. **Financial & Audit Integrity Alerts (Phase 5+):** Zero-tolerance alerting on any ledger balance mismatch, failed webhook HMAC signature, or repeated MFA lockout spike.
