# Diaspora Project Hub (DPH)
**Your Money. Your Project. Your Control.**

Diaspora Project Hub (DPH) is a production-grade Diaspora Project Execution Platform enabling Africans living abroad to initiate, monitor, verify, and complete land acquisition, construction, and business establishment projects in their home countries—starting with Nigeria and architected for pan-African expansion.

---

## Platform Applications

1. **Investor Mobile App** (`mobile/investor_app`) — Flutter (iOS & Android)
2. **Investor Web Portal** (`web/investor_portal`) — Next.js / TypeScript / Tailwind CSS
3. **Professional & Project Management Portal** (`web/professional_portal`) — Next.js / TypeScript / Tailwind CSS
4. **Administration & Operations Portal** (`web/admin_portal`) — Next.js / TypeScript / Tailwind CSS
5. **Backend Modular Monolith** (`backend/`) — Python / FastAPI / PostgreSQL 18 / Redis / Celery

---

## Monorepo Structure

```text
DIASPORA PROJECT HUB/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # Versioned REST endpoints
│   │   ├── core/            # Config, security, RBAC, logging, exceptions
│   │   ├── integrations/    # Replaceable adapters (Payment, KYC, Storage, Notif, AI)
│   │   ├── models/          # SQLAlchemy ORM models
│   │   ├── modules/         # 23 bounded domain modules
│   │   ├── repositories/    # Data access layer
│   │   ├── schemas/         # Pydantic v2 request/response schemas
│   │   └── services/        # Cross-cutting application services
│   ├── migrations/          # Alembic database migrations
│   └── tests/               # Pytest unit & integration suites
├── docs/                    # Phase 0 architecture, product, DB, security & UI specs
├── infrastructure/
│   ├── deployment/          # AWS-compatible deployment configs
│   ├── docker/              # Dockerfiles & local compose definitions
│   └── monitoring/          # Logging, metrics & alerting configs
├── mobile/
│   └── investor_app/        # Flutter mobile application
└── web/
    ├── admin_portal/        # Next.js Admin & Operations Portal
    ├── investor_portal/     # Next.js Investor Web Portal
    ├── professional_portal/ # Next.js Professional & PM Portal
    └── packages/
        ├── api-client/      # Shared typed API client
        ├── design-system/   # Shared UI tokens & components (#102B50 / #D6A84F)
        └── shared-utils/    # Shared formatting & validation helpers
```

---

## Documentation Index (Phase 0)

- [Product Requirements Document](docs/PRODUCT_REQUIREMENTS.md)
- [Software Architecture Document](docs/SOFTWARE_ARCHITECTURE.md)
- [Database Design Document](docs/DATABASE_DESIGN.md)
- [API Specification Outline](docs/API_SPECIFICATION.md)
- [Security Requirements Document](docs/SECURITY_REQUIREMENTS.md)
- [UI/UX Design Strategy & Brand System](docs/UI_UX_DESIGN_SYSTEM.md)
- [Development Roadmap](docs/DEVELOPMENT_ROADMAP.md)
- [Implementation Status](docs/IMPLEMENTATION_STATUS.md)

---

## Local Development Quickstart (Phase 1 Foundation)

```powershell
# 1. Copy environment template
Copy-Item .env.example .env

# 2. (Optional) Start containerized PostgreSQL 18, Redis 7, and Private MinIO Vault
docker compose up -d postgres redis minio

# 3. Backend API & Tests
backend\.venv\Scripts\alembic.exe -c backend\alembic.ini upgrade head
backend\.venv\Scripts\pytest.exe backend\tests -v
backend\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --reload --port 8000

# 4. Web Portals & Tests (Ports 3000, 3001, 3002)
npm test
npm run typecheck
npm run dev:investor       # http://localhost:3000
npm run dev:professional   # http://localhost:3001
npm run dev:admin          # http://localhost:3002

# 5. Flutter Investor Mobile App
cd mobile/investor_app
flutter pub get
flutter test
```

---

## Current Status

**Phase 1 (Development Environment and Foundation)** is implemented and verified. Ready to proceed to **Phase 2 (Authentication and User Management)**.
