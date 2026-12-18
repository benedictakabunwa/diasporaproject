# Product Requirements Document (PRD)
## Diaspora Project Hub (DPH)
**Tagline:** *Your Money. Your Project. Your Control.*  
**Version:** 1.0 (Phase 0 Baseline)  
**Status:** Draft for Phase 0 Approval

---

## 1. Executive Summary & Business Understanding

**Diaspora Project Hub (DPH)** is a B2C/B2B2C **Diaspora Project Execution Platform** that enables Africans living abroad to initiate, structure, monitor, and complete legitimate real-world projects in their home countries—starting with **Nigeria** and architected for pan-African expansion (Ghana, Kenya, South Africa, etc.).

### 1.1 Core Problem Statement
Diaspora citizens attempting to acquire land, build residential/commercial properties, or establish businesses back home face acute structural risks:
- **Information asymmetry & fraud:** Unverified land titles, double-sold plots, fabricated progress updates, and inflated material quotes.
- **Lack of accountability:** Informal reliance on relatives or unvetted artisans with no enforceable milestones or independent verification.
- **Financial opacity:** Inability to verify that remitted funds are applied to the intended project deliverables.

### 1.2 Product Positioning & Regulatory Boundaries
- **Not a pooled investment fund or CIS:** DPH is a *project execution and oversight platform*. Each investor initiates and controls their own project; DPH does not pool investor funds or offer speculative returns.
- **Not a bank or unlicensed escrow:** DPH **does not** hold customer deposits, operate as an escrow/payment processor, or commingle funds. Actual fund custody, escrow, and disbursements are executed exclusively by **licensed financial partners** (CBN-regulated banks/PSPs in Nigeria) via documented APIs.
- **No fabricated guarantees:** DPH never claims a property is "100% fraud-free" or a project is "guaranteed to succeed." Instead, it enforces structured evidence, independent verification, and qualified professional sign-offs.

---

## 2. Target Users & Personas

| Persona | Primary Application | Core Responsibilities & Needs |
| :--- | :--- | :--- |
| **Diaspora Investor** | Mobile App (Flutter) & Investor Web Portal (Next.js) | Initiates projects, reviews proposals/BOQs, approves contracts/milestones, tracks budgets & inspections, authorizes payments. |
| **Family Observer** | Mobile App / Investor Web Portal (Read-Only) | Explicitly authorized by Investor to view progress/photos/milestones. **Zero** authority to approve payments, alter contracts, or change ownership. |
| **Service Professional** | Professional & PM Portal (Next.js) | Architects, Engineers, Quantity Surveyors, Contractors, Property Lawyers, Land Surveyors, Business Consultants. Submits bids, BOQs, progress updates, milestone requests. |
| **Project Manager (PM)** | Professional & PM Portal | Coordinates multi-disciplinary teams, schedules tasks, manages timelines and deliverables. |
| **Independent Inspector** | Professional & PM Portal | Conducts unbiased physical site inspections, captures geo-tagged/timestamped media, logs defects, and approves/rejects milestone quality. |
| **Platform Operations & Compliance** | Admin & Operations Portal (Next.js) | Verification Officers, Finance Officers, Compliance Officers, Operations Managers, Customer Support, Admins, Super Admins. |

---

## 3. MVP Scope & Phased Category Strategy

### 3.1 MVP 1: Land & Property Acquisition (Nigeria Initial Market)
- **Investor Onboarding & KYC:** Email/phone registration, MFA, identity document submission, replaceable KYC/liveness adapter.
- **Professional Onboarding & Vetting:** Qualification/license uploads (e.g., NBA for lawyers, SURCON for surveyors, COREN/ARCON/NIQS for construction), multi-stage review (`Submitted -> Under Review -> Verified | Rejected | Suspended | Expired`).
- **Project Request & Sourcing:** Location, budget, land/property requirements.
- **Due Diligence Workflow:** Distinct tracking of *documents uploaded*, *checks requested*, *checks completed*, and *checks independently confirmed*:
  - Title document review & Land Registry search records (where available).
  - Ownership history & encumbrance checks.
  - Survey & boundary verification (beacon/charting checks).
  - Physical site inspection & legal opinion with risk classification.
- **Investor Review & Approval:** Formal acceptance/rejection of due diligence reports and acquisition proposals.
- **Financial Oversight:** Budget tracking, milestone-linked payment instructions via sandbox/licensed partner.

### 3.2 MVP 2: Residential Construction
- **Specifications & Design:** Architectural/engineering drawings, material specs, Bills of Quantities (BOQ).
- **Procurement & Contracting:** Competitive quotations, professional selection, versioned contracts.
- **Milestone-Driven Execution:** Structured construction phases (foundation, lintel, roofing, MEP, finishing) with progress photos/videos.
- **Independent Inspection & Defect Management:** Mandatory conflict-of-interest check (the builder cannot inspect their own work), defect logging, reinspection loop.
- **Milestone Payment Gate:** `Work Submitted -> Inspected -> Inspection Approved -> Investor Approved -> Payment Authorized -> Partner Instruction -> Confirmed -> Reconciled`.
- **Handover:** Completion certificates, as-built docs, and post-completion reviews.

### 3.3 Post-MVP: Business Establishment & Extensible Categories
- Designed into the data model (`project_categories`, `category_schemas`) from Day 1, deferred in UI/workflow rollout until MVP 1 & 2 are proven:
  - Retail, agriculture, manufacturing, hospitality, technology, distribution.
  - Feasibility studies, CAC/business registration coordination, equipment procurement, operational readiness checks.

---

## 4. Functional Requirements Summary

### 4.1 Four Connected Client Experiences
1. **Investor Mobile App (Flutter - iOS & Android):** Primary customer channel for on-the-go monitoring, approvals, notifications, messaging, and document viewing.
2. **Investor Web Portal (Next.js):** Desktop-optimized workspace for examining architectural drawings, detailed BOQs, financial ledgers, and multi-project portfolios.
3. **Professional & Project Management Portal (Next.js):** Workspace for bidding, BOQ preparation, task/milestone submission, inspection reporting, and payout tracking.
4. **Administration & Operations Portal (Next.js):** Internal command center for KYC/KYB verification, project oversight, dispute resolution, financial reconciliation, country configuration, and audit trails.

### 4.2 Non-Negotiable Product Rules
1. **Strict RBAC Enforcement:** All 18 roles and granular permissions enforced at the FastAPI backend layer—never solely in frontend UI.
2. **Immutable Financial Ledger:** Double-entry accounting using `Decimal` arithmetic only (zero floating-point math).
3. **Private Document Vault:** Zero public URLs for sensitive documents; all downloads use short-lived signed URLs with access logging and malware-scan hooks.
4. **Human-in-the-Loop AI:** AI may summarize reports, extract document fields, or flag BOQ cost anomalies, but **never** certifies land titles, verifies licenses, replaces physical inspections, or authorizes payments.
5. **Multi-Country Configuration:** Country-specific currencies, tax rules, payment adapters, KYC providers, and property verification procedures driven by `country_configurations` (Nigeria `NG` seeded first).
