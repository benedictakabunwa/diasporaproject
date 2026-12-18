# Software Architecture Document
## Diaspora Project Hub (DPH)
**Version:** 1.0 (Phase 0 Baseline)

---

## 1. Architectural Philosophy

DPH is designed as a **Modular Monolith** backend serving four decoupled client applications over a versioned REST API (`/api/v1`).

### Why Modular Monolith First?
- **Transactional Integrity:** Project lifecycle transitions, milestone approvals, and double-entry ledger postings require ACID transactions across modules. A modular monolith guarantees consistency without distributed-transaction (Saga/2PC) complexity.
- **Velocity & Maintainability:** Single deployment pipeline, shared domain types, and clear internal module boundaries (`app/modules/*`) allow future extraction into microservices (e.g., Ledger or AI service) if scale demands it.
- **Strict Separation of Concerns:** Modules communicate through defined service interfaces and domain events rather than cross-module raw SQL queries.

---

## 2. High-Level System Architecture

```mermaid
flowchart TB
    subgraph Clients["Client Applications"]
        M["Investor Mobile App\n(Flutter: iOS & Android)"]
        IW["Investor Web Portal\n(Next.js / TS)"]
        PW["Professional & PM Portal\n(Next.js / TS)"]
        AW["Admin & Ops Portal\n(Next.js / TS)"]
    end

    subgraph Edge["Edge & Security Layer"]
        CDN["CDN / WAF / TLS Termination"]
        GW["API Gateway / Reverse Proxy"]
    end

    subgraph Backend["Backend Modular Monolith (FastAPI / Python)"]
        API["REST API Layer (/api/v1)\nAuth, RBAC, Rate Limiting, Validation"]
        MOD["Domain Modules (23 Bounded Modules)"]
        INT["Replaceable Integration Adapters\n(Payment, KYC, Storage, Notif, AI)"]
        WRK["Background Workers (Celery)"]
    end

    subgraph Data["Data & State Layer"]
        PG[("PostgreSQL 18\nPrimary Relational DB + Ledger")]
        RD[("Redis\nCache, Sessions, Rate Limits, Broker")]
        S3[("Private Object Storage (S3-Compatible)\nEncrypted Documents & Media")]
    end

    subgraph Partners["External Licensed Partners (Adapters)"]
        BANK["Licensed Bank / PSP Partner\n(Sandbox in Dev)"]
        KYC["Identity / Liveness Provider"]
        COM["Email / SMS / Push Providers"]
        AI["AI / LLM Provider"]
    end

    M & IW & PW & AW --> CDN --> GW --> API
    API --> MOD
    MOD --> INT
    MOD --> PG
    API & WRK --> RD
    WRK --> PG
    INT --> S3 & BANK & KYC & COM & AI
```

---

## 3. Technology Stack Justification

| Layer | Technology | Justification |
| :--- | :--- | :--- |
| **Mobile** | Flutter (Dart), Riverpod, GoRouter, Dio, `flutter_secure_storage` | Single codebase for iOS & Android, native-grade performance, strong typing, predictable state management. |
| **Web Portals** | Next.js (App Router), React, TypeScript, Tailwind CSS | SSR/SSG performance, shared `@dph/design-system` & `@dph/api-client` packages in monorepo, strong type safety. |
| **Backend** | Python 3.10+, FastAPI, Pydantic v2, SQLAlchemy 2.0 (async), Alembic | High throughput async I/O, automatic OpenAPI schema generation, strict Pydantic validation, mature ecosystem for financial & AI integrations. |
| **Database** | PostgreSQL 18 | ACID compliance, `NUMERIC` fixed-precision decimals, JSONB for country-specific schemas, row-level constraints, partial indexes. |
| **Cache & Queue** | Redis + Celery | Reliable background job processing (notifications, document scanning, AI extraction, reconciliation), distributed rate limiting, token blocklist. |
| **Storage** | S3-compatible private bucket | Server-side encryption (SSE-KMS/AES256), presigned expiring URLs, zero public bucket access. |
| **Infrastructure** | Docker, Docker Compose (local), AWS-compatible (ECS/EKS, RDS, ElastiCache, S3) | Reproducible local/staging/prod parity and cloud portability. |

---

## 4. Backend Module Architecture (24 Bounded Modules)

Located under `backend/app/modules/` (covering all 23 mandated core modules plus dedicated advisory AI module):

1. `auth`: Registration, JWT (short-lived access + rotating refresh), MFA (TOTP), session/token revocation, lockout, step-up action confirmation.
2. `users`: Core user accounts, profiles, Family Observer links, preferences.
3. `investors`: Investor-specific onboarding, KYC status, authorized observers.
4. `professionals`: Service provider profiles, multi-capability tags, service locations, portfolios, references.
5. `verification`: Multi-stage KYC/KYB and professional license verification workflows (`Submitted -> Under Review -> Verified | Rejected | Suspended | Expired`).
6. `countries`: Country configurations (`NG` initial), states, cities, currencies, timezones, languages, tax & compliance rules.
7. `categories`: Extensible project categories (`land_acquisition`, `residential_construction`, `commercial_construction`, `business_establishment`, and future dynamic categories).
8. `projects`: Project requests, 22-step lifecycle state machine, configurable statuses, project members, assignments.
9. `proposals`: RFPs, professional proposals, quotations, Bills of Quantities (BOQ).
10. `contracts`: Contract templates, procurement schedules, versioned agreements, digital acceptance records.
11. `properties`: Property records, title documents, 4-stage due diligence checklists, legal opinions, survey charting records, risk classifications.
12. `finance`: Project budgets, budget items, double-entry accounting ledger (`financial_accounts`, `ledger_transactions`, `ledger_entries`), FX rate snapshots.
13. `payments`: Payment instructions, 8-stage milestone payment orchestration, idempotency keys, HMAC-verified provider webhooks, refunds/reversals, reconciliation.
14. `milestones`: Milestone definitions, completion submissions, evidence links, approval gates.
15. `inspections`: Independent inspector assignment, mandatory conflict-of-interest checks, inspection reports, geo-tagged media (with explicit GPS consent), defect & reinspection tracking, report versioning.
16. `documents`: Private vault metadata, 15+ document categories, versioning, upload magic-byte validation, malware-scan integration hook, short-lived presigned URLs, access logs, retention policies.
17. `messaging`: Project-scoped investor-professional conversations, messages, secure file attachments.
18. `notifications`: In-app notification center, preferences, multi-channel provider abstraction (email, SMS, push), administrative announcements.
19. `disputes`: Structured complaints linked to project/professional/milestone/transaction, evidence attachments, party responses, escalation, resolution history.
20. `reviews`: Post-completion project and professional ratings & verified reviews.
21. `analytics`: Real-data KPI aggregations for Investor, Professional, and Administration dashboards (zero fabricated metrics).
22. `audit`: Append-only system, financial, and administrative audit trail with actor, timestamp, IP, and before/after diffs.
23. `country_integrations`: Country-specific regulatory, registry, tax, licensing-body (e.g., Nigeria COREN/ARCON/NBA/SURCON/NIQS/CAC), and regional payment/KYC adapter bindings.
24. `ai_assistant`: Replaceable AI provider adapter for document field extraction, quotation/BOQ cost-variation analysis, delay indicators, and investor-friendly progress summaries (strictly advisory; human-in-the-loop enforced).

---

## 5. Integration Adapter Pattern

All external dependencies sit behind abstract Python interfaces (`abc.ABC`) in `backend/app/integrations/`:
- `PaymentProviderAdapter`: `SandboxPaymentAdapter` (dev/staging) vs. `LicensedBankAdapter` (production, feature-flagged off until legal/compliance sign-off).
- `KYCProviderAdapter`: `ManualReviewAdapter` / `SandboxKYCAdapter` vs. licensed ID/liveness provider.
- `StorageAdapter`: `LocalPrivateStorageAdapter` (dev) vs. `S3PrivateStorageAdapter`.
- `NotificationAdapter`: Email (SES/SMTP), SMS (Termii/Twilio), Push (FCM).
- `AIProviderAdapter`: Document OCR/extraction and advisory summarization.

**Rule:** Simulated/sandbox adapters must explicitly tag all records with `is_sandbox = True` and never masquerade as live financial or verified regulatory checks.

---

## 6. Financial & Milestone State Machine

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> WorkSubmitted : Professional submits evidence
    WorkSubmitted --> InspectionScheduled : Independent Inspector assigned
    InspectionScheduled --> InspectionRejected : Defects found
    InspectionRejected --> WorkSubmitted : Corrections submitted
    InspectionScheduled --> InspectionApproved : Inspector signs off
    InspectionApproved --> InvestorApproved : Investor authorizes milestone
    InvestorApproved --> PaymentInstructionCreated : Finance/System creates instruction
    PaymentInstructionCreated --> SubmittedToPartner : Sent to Licensed Bank/PSP
    SubmittedToPartner --> PaymentConfirmed : Verified Webhook / Settlement
    PaymentConfirmed --> Reconciled : Matched against bank statement
```

---

## 7. Multi-Country & Multi-Currency Strategy

- Every project, budget, ledger transaction, and payment instruction carries an explicit ISO 4217 `currency_code` (e.g., `NGN`, `USD`, `GBP`, `EUR`, `GHS`, `KES`).
- **No silent currency mixing:** Balances are aggregated strictly per currency. Cross-currency conversions record the exact `exchange_rate`, `rate_source`, and `rate_timestamp` on the transaction.
- Country rules (supported payment providers, KYC document types, property verification steps, professional licensing bodies) live in `country_configurations` JSONB + relational lookup tables, allowing Nigeria (`NG`) to launch first and Ghana (`GH`), Kenya (`KE`), or South Africa (`ZA`) to be enabled via configuration.


---

## 8. Project Lifecycle State Machine (16 Standard Configurable Statuses)

Every transition across the 22-step project lifecycle emits an immutable `project_status_transitions` / `audit_logs` record capturing `from_status`, `to_status`, `actor_user_id`, `timestamp`, and `supporting_evidence_ids`:

`Draft` -> `Submitted` -> `Under Review` -> `Awaiting Proposals` -> `Proposal Received` -> `Awaiting Approval` -> `Contract Preparation` -> `Awaiting Funding` -> `Active` <-> (`Inspection Pending` -> `Awaiting Milestone Approval` -> `Payment Processing`) -> `Completed`

**Exception & Terminal Branches:**
- `On Hold`: Pausable from `Active`, `Awaiting Funding`, or `Inspection Pending` with mandatory reason code.
- `Disputed`: Triggered when an active formal dispute places milestone disbursements on hold per contractual rules.
- `Cancelled`: Permitted prior to active disbursement or via documented termination settlement workflow.

---

## 9. Local Windows Development vs. Containerized Deployment Parity

Based on the Phase 0 workspace audit on Windows:
- **Containerized Mode (Target Parity):** `docker-compose.yml` defines `backend`, `celery_worker`, `postgres:18`, `redis:7`, and local S3-compatible private storage (MinIO) for full AWS parity.
- **Native Hybrid Mode (Immediate Windows Fallback):** Connects FastAPI (Python 3.10 `.venv`) and Next.js (Node 22) directly to the detected local **PostgreSQL 18.1** (`C:\Program Files\PostgreSQL\18`) plus Redis via WSL2/Memurai, ensuring Phase 1 is never blocked if Docker Desktop is not running locally.
