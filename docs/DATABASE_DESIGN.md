# Database Design Document
## Diaspora Project Hub (DPH)
**Engine:** PostgreSQL 18  
**Version:** 1.0 (Phase 0 Baseline)

---

## 1. Core Design Principles

1. **Referential Integrity:** Strict foreign keys (`ON DELETE RESTRICT` for financial/audit records, `CASCADE` only for owned child metadata where appropriate).
2. **Monetary Precision:** All monetary columns use `NUMERIC(19, 4)` paired with `CHAR(3)` ISO 4217 `currency_code`. **Floating-point types (`FLOAT`, `DOUBLE PRECISION`) are strictly prohibited for money.**
3. **Immutable Audit & Ledger Tables:** `ledger_transactions`, `ledger_entries`, and `audit_logs` are append-only. Corrections are recorded as reversing/compensating entries, never `UPDATE` or `DELETE`.
4. **UUID Primary Keys:** `UUID` (v4/v7) primary keys prevent enumeration attacks on public-facing APIs.
5. **Soft Deletes & Timestamps:** Operational entities include `created_at`, `updated_at` (`TIMESTAMPTZ` UTC), and `deleted_at` where soft deletion is permitted.

---

## 2. Entity-Relationship Overview

```mermaid
erDiagram
    users ||--|| user_profiles : has
    users ||--o{ user_roles : assigned
    roles ||--o{ user_roles : grants
    roles ||--o{ role_permissions : has
    permissions ||--o{ role_permissions : defines
    users ||--o| professional_profiles : "may have"
    professional_profiles ||--o{ professional_qualifications : holds
    professional_profiles ||--o{ professional_licences : holds
    users ||--o{ verification_requests : submits

    countries ||--o{ states : contains
    states ||--o{ cities : contains
    countries ||--|| country_configurations : configures

    users ||--o{ project_requests : initiates
    project_categories ||--o{ project_requests : classifies
    project_requests ||--o| projects : "converts to"
    projects ||--o{ project_members : includes
    projects ||--o{ project_proposals : receives
    project_proposals ||--o{ bills_of_quantities : details
    projects ||--o{ contracts : governed_by
    contracts ||--o{ contract_versions : versions

    projects ||--o{ properties : targets
    properties ||--o{ property_verifications : undergoes

    projects ||--|| project_budgets : has
    project_budgets ||--o{ budget_items : contains
    projects ||--o{ project_milestones : tracks
    project_milestones ||--o{ milestone_submissions : receives
    project_milestones ||--o{ inspections : verified_by
    inspections ||--o{ inspection_findings : records

    projects ||--o{ financial_accounts : owns
    financial_accounts ||--o{ ledger_entries : posts
    ledger_transactions ||--|{ ledger_entries : balances
    project_milestones ||--o{ payment_instructions : triggers
    payment_instructions ||--o{ payment_references : tracks
    payment_instructions ||--o{ reconciliations : verified_by
```

---

## 3. Domain Entity Inventory & Key Constraints

### 3.1 Identity, Access Control & Verification
- **`users`**: `id (UUID PK)`, `email (UNIQUE, citext/lower)`, `phone_number (UNIQUE)`, `password_hash`, `is_email_verified`, `is_phone_verified`, `mfa_enabled`, `mfa_secret_encrypted`, `status (active|suspended|locked)`, `failed_login_attempts`, `locked_until`.
- **`user_profiles`**: `user_id (PK/FK)`, `first_name`, `last_name`, `nationality_country_id`, `residence_country_id`, `preferred_language`, `timezone`, `avatar_document_id`.
- **`roles`**, **`permissions`**, **`role_permissions`**, **`user_roles`**: Supports all 18 initial roles, multi-role assignments, and optional `scope_project_id` (critical for `Family Observer` read-only access scoped to specific projects).
- **`professional_profiles`**: `id`, `user_id (UNIQUE FK)`, `business_name`, `bio`, `years_experience`, `verification_status (submitted|under_review|verified|rejected|suspended|expired)`, `verified_at`, `verified_by`.
- **`professional_categories`**, **`professional_qualifications`**, **`professional_licences`**: Stores regulatory body (e.g., COREN, ARCON, NBA, SURCON, NIQS), license number, expiry date, and supporting `document_id`.
- **`verification_requests`** & **`verification_records`**: Tracks every KYC/KYB/License review step, reviewer ID, provider adapter used, and outcome notes.

### 3.2 Geography & Multi-Country Configuration
- **`countries`**: `id`, `iso_code (CHAR 2, UNIQUE)`, `name`, `default_currency (CHAR 3)`, `phone_code`, `is_active`.
- **`states`**, **`cities`**: Hierarchical location tables linked to `countries`.
- **`country_configurations`**: `country_id (UNIQUE FK)`, `supported_currencies (JSONB)`, `payment_providers (JSONB)`, `kyc_providers (JSONB)`, `property_verification_rules (JSONB)`, `tax_rules (JSONB)`, `licensing_bodies (JSONB)`, `compliance_flags (JSONB)`.

### 3.3 Projects, Proposals, Contracts & Properties
- **`project_categories`**: `id`, `slug (UNIQUE)`, `name`, `is_active`, `metadata_schema (JSONB)` — enables extensible categories.
- **`project_requests`**: Investor's initial brief, target `country_id`, `state_id`, `city_id`, `estimated_budget`, `currency_code`, `status`.
- **`projects`**: `id`, `project_request_id`, `investor_id (FK users)`, `category_id`, `country_id`, `title`, `status`, `currency_code`, `started_at`, `completed_at`.
- **`project_members`**: `project_id`, `user_id`, `role_id`, `is_read_only (BOOLEAN)`, `can_approve_payments (BOOLEAN DEFAULT FALSE)`, `invited_by`. *Constraint: Family Observers always have `is_read_only = TRUE` and `can_approve_payments = FALSE`.*
- **`project_locations`**: Address, LGA/district, optional `latitude`/`longitude` (`NUMERIC(9,6)`).
- **`project_proposals`**, **`quotations`**, **`bills_of_quantities`**: Line-item cost breakdowns (`quantity`, `unit`, `unit_price NUMERIC(19,4)`, `total_price NUMERIC(19,4)`).
- **`contracts`** & **`contract_versions`**: Immutable versioned contract documents, investor & professional acceptance timestamps/IPs.
- **`properties`**, **`property_documents`**, **`property_verifications`**: Tracks title type (e.g., C of O, Governor's Consent, Deed of Assignment), registry search status, survey charting status, encumbrance check, legal opinion, and `risk_classification (low|medium|high|critical)`.

### 3.4 Execution, Milestones & Inspections
- **`project_budgets`** & **`budget_items`**: Approved baseline budget vs. committed vs. disbursed amounts.
- **`project_milestones`**: `id`, `project_id`, `sequence_order`, `title`, `amount NUMERIC(19,4)`, `currency_code`, `status`, `requires_independent_inspection (BOOLEAN DEFAULT TRUE)`.
- **`milestone_submissions`**: Submitted by contractor/PM with evidence `document_id` links.
- **`inspections`** & **`inspection_findings`**: `inspector_id (FK users)`, `scheduled_at`, `completed_at`, `gps_lat`, `gps_lng`, `gps_consented (BOOLEAN)`, `overall_status (approved|rejected|reinspection_required)`. *Application & DB rule: `inspector_id` must not match the submitting contractor/PM.*

### 3.5 Financial Management & Double-Entry Ledger
- **`financial_accounts`**: Ledger accounts per project/platform/partner (`account_type`: `project_budget_allocation`, `milestone_payable`, `platform_fee_receivable`, `partner_settlement`, `refund_clearing`), `currency_code`.
- **`ledger_transactions`**: `id`, `idempotency_key (UNIQUE)`, `project_id`, `reference_type`, `reference_id`, `description`, `is_sandbox (BOOLEAN)`, `created_at`.
- **`ledger_entries`**: `id`, `transaction_id (FK)`, `account_id (FK)`, `entry_type (DEBIT|CREDIT)`, `amount NUMERIC(19,4) CHECK (amount > 0)`, `currency_code`. *Invariant: Sum of DEBITs equals sum of CREDITs per `transaction_id` and `currency_code`.*
- **`payment_instructions`**: Links an approved milestone to a partner payout request (`status`: `draft|authorized|submitted|confirmed|failed|reversed`), `is_sandbox`.
- **`payment_references`**, **`reconciliations`**, **`invoices`**, **`receipts`**: External bank/PSP references, webhook payload hashes, reconciliation status, and tax/receipt records.

### 3.6 Documents, Communication, Disputes & Audit
- **`documents`** & **`document_versions`**: `storage_key`, `mime_type`, `size_bytes`, `sha256_checksum`, `malware_scan_status (pending|clean|infected)`, `access_level (private|project_members|admin_only)`.
- **`document_access_logs`**: Logs every presigned URL generation (`user_id`, `document_id`, `ip_address`, `accessed_at`).
- **`conversations`** & **`messages`**: Project-scoped threads with optional attachment `document_id`.
- **`notifications`**: In-app notification records + delivery status for email/SMS/push.
- **`disputes`** & **`dispute_evidence`**: Links to `project_id`, optional `milestone_id` or `payment_instruction_id`, status, resolution summary.
- **`reviews`**: Investor ratings tied to completed projects.
- **`audit_logs`**: `id`, `actor_user_id`, `action`, `resource_type`, `resource_id`, `old_values (JSONB)`, `new_values (JSONB)`, `ip_address`, `user_agent`, `created_at`.
- **`system_settings`**: Global feature flags (e.g., `live_payments_enabled = false`).

---

## 4. Indexing & Performance Strategy

- Composite B-Tree indexes on `(project_id, status)`, `(user_id, created_at DESC)`, `(account_id, created_at)`.
- Unique partial index on `users(lower(email)) WHERE deleted_at IS NULL`.
- GIN indexes on `country_configurations` JSONB fields where queried.
- Keyset/cursor pagination for `ledger_entries`, `audit_logs`, `messages`, and `notifications`.


---

## 5. Financial Ledger Accounting Rules & Epistemic Evidence Constraints

### 5.1 Double-Entry Chart of Accounts & Posting Invariants
DPH never holds funds directly; the ledger is an orchestration and reconciliation mirror of funds held by the **Licensed Financial Partner**:

| Business Event | Debit Account | Credit Account | Triggering Condition |
| :--- | :--- | :--- | :--- |
| **1. Partner Funding Confirmed** | `partner_custody_balance` (Asset Mirror) | `project_funding_allocated` (Project Equity/Liability Mirror) | Verified webhook/confirmation from Licensed Bank Partner |
| **2. Milestone Authorized** | `project_funding_allocated` | `milestone_payable_authorized` | Inspection Approved + Investor Step-Up Approval |
| **3. Partner Disbursement Confirmed** | `milestone_payable_authorized` | `partner_custody_balance` (+ `platform_fee_receivable` if applicable) | Verified payout settlement reference from Licensed Bank Partner |
| **4. Reversal / Refund** | Reversing Debit (Compensating Entry) | Reversing Credit (Compensating Entry) | Dispute resolution or failed settlement reversal (`reverses_transaction_id`) |

- **Database Triggers:** PostgreSQL `BEFORE UPDATE OR DELETE` trigger on `ledger_transactions`, `ledger_entries`, and `audit_logs` raises an exception (`immutable_table_violation`). A deferred constraint trigger validates `SUM(CASE WHEN entry_type='DEBIT' THEN amount ELSE -amount END) = 0` per `(transaction_id, currency_code)` before commit.
- **Multi-Currency & FX Snapshots (`exchange_rate_snapshots`):** Stores `id`, `base_currency`, `quote_currency`, `rate NUMERIC(19,8)`, `provider_source`, `captured_at`. Balances are never summed across distinct currencies without an explicit conversion display layer marked as indicative.

### 5.2 Four-Tier Property & Milestone Verification Epistemology
To prevent premature or misleading trust signals, `property_verifications` enforces two orthogonal columns:
1. **`evidence_stage`**:
   - `DOCUMENT_UPLOADED` — Raw file provided; zero verification implied.
   - `CHECK_REQUESTED` — Assigned to a vetted Property Lawyer, Land Surveyor, or Independent Inspector.
   - `CHECK_COMPLETED` — Assigned specialist submitted signed report and risk classification.
   - `INDEPENDENTLY_CONFIRMED` — Cross-checked by DPH Verification Officer / official registry receipt / secondary independent review.
2. **`outcome_status`**: `pending | clear | caveats_noted | adverse_finding | inconclusive_registry_unavailable`.
