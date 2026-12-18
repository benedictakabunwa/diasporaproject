# Security Requirements Document
## Diaspora Project Hub (DPH)
**Standard Alignment:** OWASP ASVS Level 2, OWASP API Security Top 10, Nigeria Data Protection Act (NDPA) 2023  
**Version:** 1.0 (Phase 0 Baseline)

---

## 1. Authentication & Session Security

- **Password Hashing:** `Argon2id` (via `pwdlib`/`argon2-cffi`) with strong memory/time cost parameters. Minimum 12-character password policy with breach-list check support.
- **Token Architecture:**
  - Short-lived JWT Access Tokens (15 minutes), signed with RS256/EdDSA (or HS256 in local dev only).
  - Rotating Refresh Tokens (7–30 days) stored as SHA-256 hashes in PostgreSQL/Redis; reuse of a revoked refresh token immediately invalidates the entire token family.
- **Multi-Factor Authentication (MFA):** Mandatory TOTP MFA for all Admin/Operations/Finance/Compliance roles; strongly encouraged and supported for Investors and Professionals (required before high-value payment authorization).
- **Brute-Force & Account Lockout:** Exponential backoff + temporary account lockout after 5 consecutive failed logins, logged to `audit_logs`.

---

## 2. Authorization & Backend RBAC

- **Zero Trust Frontend:** Every API endpoint enforces RBAC and object-level ownership (`BOLA/IDOR` protection) via FastAPI dependency injection (`require_permission("milestone:approve")`, `require_project_access(allow_observer=False)`).
- **18 Initial Roles:** Investor, Professional, Project Manager, Contractor, Property Lawyer, Land Surveyor, Architect, Engineer, Quantity Surveyor, Independent Inspector, Verification Officer, Operations Manager, Finance Officer, Compliance Officer, Customer Support, Administrator, Super Administrator, Family Observer.
- **Family Observer Hardening:** Explicitly restricted to `GET` read-only endpoints for projects where the Investor granted access. Blocked at the dependency layer from all `POST/PATCH/DELETE` mutations, payment approvals, contract signing, and private identity documents.
- **Conflict-of-Interest Guard:** Backend rejects assigning an `Independent Inspector` to a milestone or project where that user is also the submitting Contractor, Builder, or Project Manager.

---

## 3. Financial & Payment Security

- **No Floating-Point Money:** Strict `Decimal` in Python and `NUMERIC(19,4)` in PostgreSQL.
- **Idempotency:** Every payment instruction and ledger posting requires a unique `idempotency_key` to prevent duplicate disbursements on network retries.
- **Webhook Verification:** All payment provider webhooks must pass cryptographic signature verification (HMAC-SHA256/SHA512) and replay-timestamp validation before processing.
- **Dual-Control & Feature Flag:** Live financial disbursement is disabled by default (`LIVE_PAYMENTS_ENABLED=false`) until legal, CBN/partner, and security sign-offs are completed.

---

## 4. Document & Data Protection

- **Private Storage Only:** S3 buckets block all public access (`BlockPublicAcls=true`, `BlockPublicPolicy=true`).
- **Upload Validation:** Server-side MIME-type verification (magic bytes, not just file extension), strict size limits, and asynchronous malware scanning hook (`malware_scan_status`) before a document becomes downloadable.
- **Presigned URLs:** Download links expire in 60–300 seconds and are generated only after RBAC verification and `document_access_logs` insertion.
- **Encryption:** TLS 1.2+/1.3 in transit; AES-256 / KMS encryption at rest for object storage, database volumes, and sensitive columns (e.g., `mfa_secret_encrypted`).
- **PII-Safe Logging:** Structured JSON logs must redact `password`, `token`, `authorization`, `mfa_secret`, `bvn`/`nin`, and bank account numbers.

---

## 5. API & Infrastructure Hardening

- **CORS:** Strict allowlist of the three web portal origins (no `*` wildcard with credentials).
- **Input Validation:** Strict Pydantic v2 schemas (`extra="forbid"` on sensitive payloads), SQLAlchemy parameterized queries (zero raw string-interpolated SQL).
- **Security Headers:** `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Content-Security-Policy` on Next.js portals.
- **Secrets Management:** Environment variables in local `.env` (gitignored); AWS Secrets Manager / Parameter Store in staging & production.


---

## 6. Role-Based Access Control (18-Role Capability Summary) & Step-Up Confirmation

| Role Group | Roles Included | Key Backend Enforcement Rules |
| :--- | :--- | :--- |
| **Customer & Delegate** | `Investor` (1), `Family Observer` (18) | `Investor` owns project decisions, contract sign-off, and payment authorization. `Family Observer` is strictly read-only (`GET`) on explicitly authorized `project_id`s—zero write, contract, financial, or KYC access. |
| **Execution Specialists** | `Professional` (2), `Project Manager` (3), `Contractor` (4), `Property Lawyer` (5), `Land Surveyor` (6), `Architect` (7), `Engineer` (8), `Quantity Surveyor` (9) | Users may hold multiple verified capabilities. Can view assigned opportunities/projects, submit proposals/BOQs, upload deliverables, and request milestone completion. Cannot approve own milestones or authorize payouts. |
| **Independent Assurance** | `Independent Inspector` (10) | Submits timestamped/geo-tagged inspection reports and approves/rejects work quality. **Hard COI block:** cannot inspect any project/milestone where they hold an execution role or organizational link. |
| **Platform Governance & Ops** | `Verification Officer` (11), `Operations Manager` (12), `Finance Officer` (13), `Compliance Officer` (14), `Customer Support` (15), `Administrator` (16), `Super Administrator` (17) | Mandatory MFA. Separation of duties enforced: `Verification Officer` approves KYC/licenses; `Finance Officer` monitors payment reconciliation; `Compliance Officer` audits AML/disputes/holds; `Super Administrator` manages RBAC & country configs. Every action writes to `audit_logs`. |

- **Sensitive Action Confirmation:** High-impact actions (authorizing milestone payout, signing/amending contracts, changing bank payout accounts, modifying RBAC roles, toggling country compliance settings) require fresh step-up verification (TOTP/re-auth token `< 5 minutes` old).

---

## 7. Privacy & Regulatory Compliance Boundaries (Nigeria Initial Market)

- **NDPA 2023 (Nigeria Data Protection Act):** Lawful basis & explicit consent capture (including optional GPS metadata on inspections), data minimization, encrypted PII storage, subject access/export support, and configurable document retention schedules (statutory retention for financial/contractual records vs. purge workflow for withdrawn unverified profiles).
- **CBN & Financial Services Boundary:** DPH is strictly a project governance and software orchestration platform—never taking deposits, holding escrow directly, or processing unregulated payments. All funds reside with CBN-licensed banking/payment partners.
- **SEC Boundary:** DPH supports individual self-directed projects only; collective investment pools, crowdfunding, and speculative return offerings are excluded by architecture and product policy.
- **Professional & Property Law Boundary:** Legal title opinions must be authored by verified `Property Lawyer`s (NBA) and survey charting by verified `Land Surveyor`s (SURCON). Software statuses never substitute for statutory land registry perfection or Governor's Consent.
