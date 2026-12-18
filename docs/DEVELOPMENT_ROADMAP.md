# Development Roadmap
## Diaspora Project Hub (DPH)
**Version:** 1.0 (Phase 0 Baseline)

---

## Phased Delivery Plan

| Phase | Scope & Key Deliverables | Entry / Exit Gate |
| :--- | :--- | :--- |
| **Phase 0: Discovery, Architecture & Foundation** | Environment audit, monorepo skeleton, PRD, Architecture, DB Design, API Outline, Security, UI/UX Design System, Roadmap. | **Current Phase.** Exit requires explicit user approval. |
| **Phase 1: Dev Environment & Foundation** | FastAPI core, PostgreSQL 18 + Alembic baseline, Redis/Celery config, Docker Compose, `@dph/design-system`, Next.js portals & Flutter app skeletons, CI/test harness. | Prerequisite: Local/Docker Postgres & Flutter access confirmed or configured. |
| **Phase 2: Auth, RBAC & Verification** | Registration, Argon2id auth, JWT + rotating refresh, TOTP MFA, 18-role backend RBAC, Family Observer read-only enforcement, Professional onboarding & Verification Officer workflow. | Exit: Auth & RBAC integration tests passing. |
| **Phase 3: Project Management Foundation** | Country/currency config (`NG` seeded), Project Categories, Project Requests, Professional Directory, Proposals, BOQs, Project Budgets, Versioned Contracts. | Exit: End-to-end RFP -> Proposal -> Contract flow tested. |
| **Phase 4: Property & Construction Modules** | Land/Property due diligence checklists (title, survey, legal opinion, risk rating), Construction milestones, Independent Inspector assignment (with COI guard), Defect/reinspection loop, Private Document Vault. | Exit: MVP 1 & MVP 2 core workflows operational. |
| **Phase 5: Financial Management** | Double-entry ledger (`Decimal`), milestone payment gate, Sandbox Payment Adapter, HMAC webhook handler, Reconciliation & financial reporting. (`LIVE_PAYMENTS_ENABLED=false`). | Exit: Ledger balance invariants & idempotency tests 100% passing. |
| **Phase 6: Communication & Disputes** | Project-scoped messaging, Notification Center + Email/SMS/Push adapters, Dispute intake, evidence, escalation & resolution workflow. | Exit: Real-time/async notification & dispute tests passing. |
| **Phase 7: AI Capabilities** | Replaceable AI adapter for document data extraction, BOQ cost-anomaly flagging, and investor-friendly progress summaries (strictly advisory). | Exit: AI guardrails verified (zero autonomous approvals). |
| **Phase 8: Testing & Quality Assurance** | Full Pytest suite, Flutter widget/integration tests, Playwright E2E across all 3 web portals, OWASP security audit, responsive & performance testing. | Exit: Zero critical/high defects open. |
| **Phase 9: Deployment & Production Prep** | AWS-compatible IaC, automated DB backups/PITR, structured logging/monitoring, secrets management, disaster recovery runbook, App Store/Play Store prep. | Exit: Legal/compliance sign-off before enabling live financial partners. |
