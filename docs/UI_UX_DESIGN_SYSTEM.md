# UI/UX Design Strategy & Brand Design System
## Diaspora Project Hub (DPH)
**Tagline:** *Your Money. Your Project. Your Control.*  
**Version:** 1.0 (Phase 0 Baseline)

---

## 1. Brand Identity & Visual Direction

DPH bridges international fintech trust with architectural precision. The interface must feel calm, authoritative, transparent, and effortless—never cluttered or template-like.

### 1.1 Official Colour Tokens
| Token Name | Hex | Usage |
| :--- | :--- | :--- |
| `--color-navy-900` (Primary) | `#102B50` | Primary headers, sidebars, primary CTAs, brand anchors |
| `--color-navy-800` | `#183B6B` | Hover states for primary buttons, active nav items |
| `--color-gold-500` (Accent) | `#D6A84F` | Key highlights, verified badges, milestone progress accents, secondary CTAs |
| `--color-gold-100` | `#FAF3E3` | Subtle highlight backgrounds, pending-action banners |
| `--color-white` | `#FFFFFF` | Card surfaces, modal backgrounds, clean reading areas |
| `--color-slate-100` (Neutral BG) | `#E9EEF4` | App canvas / page background |
| `--color-charcoal-900` (Text) | `#253447` | Primary body text and headings |
| `--color-charcoal-600` | `#526277` | Secondary labels, metadata, captions |
| `--color-border` | `#D3DCE6` | Hairline 1px card/table dividers |
| `--color-success` | `#1F7A5C` | Verified, approved, paid, completed |
| `--color-warning` | `#C77D1A` | Under review, inspection pending, attention needed |
| `--color-danger` | `#B83232` | Rejected, disputed, high risk, overdue |

### 1.2 Typography
- **Primary Font:** `Inter` (web & mobile) with `Manrope` optional for display headings; tabular numerals (`font-variant-numeric: tabular-nums`) mandatory for all monetary figures, BOQs, and dates.
- **Scale:** Display `28–32px` (SemiBold), H1 `24px`, H2 `20px`, H3 `16px`, Body `14–15px` (line-height `1.5`), Caption `12px`.

### 1.3 Spacing, Radii & Elevation
- **8px Grid System:** Base spacing unit `4px` / `8px` (`8, 12, 16, 24, 32, 48`).
- **Border Radius:** Cards `12px`, Buttons/Inputs `8px`, Badges/Pills `9999px`.
- **Elevation:** Minimalist hairline borders (`1px solid #D3DCE6`) with subtle soft shadows (`0 2px 8px rgba(16, 43, 80, 0.06)`)—no heavy drop shadows.

---

## 2. Logo & Brand Asset Placeholders

- **Direction:** Geometric architectural/bridge mark combined with a subtle shield/trust motif in Deep Navy (`#102B50`) and Premium Gold (`#D6A84F`).
- **Phase 0/1 Rule:** Use a clearly labelled `DPH_TEMP_LOGO` SVG placeholder component supporting `full`, `icon-only`, `light-bg`, `dark-bg`, `favicon`, and `app-icon` variants until official brand assets are supplied.

---

## 3. Portal Differentiation Strategy (Same System, Tailored UX)

1. **Investor Mobile App (Flutter):**
   - Thumb-friendly 4-tab bottom navigation (`Home`, `Projects`, `Finances`, `Messages`), plus top-right Notification & Profile access.
   - Action-first cards: *"1 Milestone Awaiting Your Approval"*, *"New Inspection Report Ready"*.
   - Full-screen photo/video evidence viewer and clear step-by-step milestone stepper.
2. **Investor Web Portal (Next.js):**
   - Left sidebar + top utility bar. Optimized for side-by-side comparison of BOQs, multi-page architectural drawings, land due-diligence checklists, and exportable financial ledgers.
3. **Professional & Project Management Portal (Next.js):**
   - Operational workspace focused on RFP/opportunities, BOQ builder tables, task/milestone submission forms, geo-tagged inspection report entry, and payout status tracking.
4. **Administration & Operations Portal (Next.js):**
   - High-density, audit-ready command center: KYC/KYB document split-screen reviewer, financial reconciliation tables, dispute case timeline, country configuration manager, and immutable audit log viewer.

---

## 4. Reusable Component & State Standards

Every screen across Flutter and Next.js must implement:
- **4 Mandatory UI States:** `Loading` (skeleton shimmer), `Empty` (clear explanation + primary next action), `Error` (recoverable message + retry), and `Success` (explicit confirmation).
- **Status Badges:** Consistent semantic pills for Verification (`Submitted`, `Under Review`, `Verified`, `Rejected`, `Suspended`, `Expired`) and Milestone/Payment stages.
- **Accessibility:** WCAG 2.1 AA contrast compliance, visible focus rings for keyboard navigation on web, and minimum `44x44px` touch targets on mobile.


---

## 5. Complete Design System Component Inventory (19 Core Primitives)

Before building feature screens in Phase 1+, `@dph/design-system` (Web) and `lib/core/design_system/` (Flutter) must define and test:
1. **Colour Tokens** (Navy `#102B50`, Gold `#D6A84F`, White `#FFFFFF`, Light Slate `#E9EEF4`, Charcoal `#253447`, semantic status ramps)
2. **Typography Scale** (`Inter` / `Manrope` + `tabular-nums` financial numerals)
3. **Spacing System** (4px/8px spatial scale)
4. **Border Radii** (`8px` controls, `12px` cards/modals, `9999px` badges)
5. **Shadows & Hairline Borders** (subtle navy-tinted elevation, `1px solid #D3DCE6`)
6. **Buttons** (Primary Navy, Accent Gold, Secondary Outline, Ghost, Destructive, Loading state)
7. **Inputs & Form Controls** (Text, Currency `Decimal` input, Phone with country dialer, Select, File dropzone with validation feedback, OTP/MFA input)
8. **Cards** (KPI Summary Card, Project Progress Card, Action-Required Banner Card, Evidence Media Card)
9. **Modals & Drawers** (Step-up MFA Confirmation Modal, Document Preview Drawer, Dispute Submission Modal)
10. **Data Tables** (Sortable/filterable BOQ tables, Double-Entry Ledger tables, Admin Verification queues with pagination)
11. **Navigation** (Mobile 4-tab Bottom Nav; Web collapsible Sidebar + Breadcrumb Header + Role Context Switcher)
12. **Status Indicators** (Distinct semantic badges for Verification 6-state, Project 16-state, Evidence 4-tier, Payment 8-stage)
13. **Notifications & Toasts** (In-app Notification Drawer, Urgent Action Alerts, Non-intrusive Toasts)
14. **Charts** (Budget Allocated vs. Committed vs. Disbursed bar/donut charts, Milestone burn-up—driven strictly by real DB figures or explicitly badged dev fixtures)
15. **Progress Indicators** (22-step Lifecycle Timeline, Milestone Stepper, File Upload Progress)
16. **Loading States** (Layout-matched skeleton loaders—no jarring layout shifts)
17. **Empty States** (Domain-specific guidance + clear primary CTA)
18. **Error States** (Plain-language explanation, `request_id` reference, and Retry action)
19. **Success States** (Timestamped receipt/confirmation summary with next-step guidance)

---

## 6. Mandatory Screen Inventory & QA Gate

### 6.1 Flutter Investor Mobile App (22 Dedicated Mobile-Native Screens)
1. Splash Screen (`DPH_TEMP_LOGO` on `#102B50`)
2. Onboarding Carousel (Trust, Verification, Milestone Control)
3. Registration (Email/Phone + Country of Residence)
4. Login (with MFA & Biometric unlock support)
5. Identity Verification (KYC document & selfie/liveness flow)
6. Investor Dashboard (KPIs, Action-Required cards, Active Projects, Recent Activity)
7. Project Discovery & Categories (Land Acquisition, Residential Construction, Business preview)
8. Project Request Creation (Guided multi-step wizard)
9. Professional Marketplace (Verified directory with filters & credentials)
10. Professional Profiles (Verified licences, portfolio, completed DPH reviews)
11. Project Details Workspace (Overview, Team, Observers, Contracts)
12. Project Progress Timeline (Chronological updates, photos, videos)
13. Milestone Tracking & Approval (8-stage gate visualization + Step-up Approve/Reject)
14. Financial Summaries (Approved Budget, Disbursed, Remaining per currency)
15. Transaction History (Immutable ledger entries & partner references)
16. Secure Document Viewer (Expiring presigned preview for titles, surveys, drawings, contracts)
17. Inspection Reports (Independent inspector findings, GPS/timestamp metadata, defect photos)
18. Project Messaging (Scoped threads with professionals & PMs + attachments)
19. Notification Centre (Categorised alerts: Milestones, Inspections, Payments, Disputes)
20. User Profile (Personal details, verification badge, Family Observer management)
21. Account Settings & Security (MFA setup, password, active sessions, notification prefs)
22. Help, Support & Dispute Filing (Structured complaint wizard & support tickets)

### 6.2 Screen Completion QA Checklist
No mobile or web screen may be marked complete until verified across:
- Responsive breakpoints (Mobile `360px–430px`, Tablet `768px–1024px`, Desktop `1280px–1920px+`).
- Spacing, alignment, tabular number alignment, and WCAG AA contrast (`>= 4.5:1`).
- Keyboard navigation & focus states (Web) and `44x44px` touch targets (Mobile).
- All 4 states (`Loading`, `Empty`, `Error`, `Success`) implemented without dead buttons or unmarked fake data.
