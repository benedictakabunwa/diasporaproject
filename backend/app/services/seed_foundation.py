"""Idempotent baseline seeder for Nigeria (`NG`), 18 RBAC roles, and safety flags."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.roles import READ_ONLY_ROLES, SystemRole
from app.models.foundation import Country, CountryConfiguration, Role, State, SystemSetting
from app.models.identity import ProfessionalCategory
from app.models.projects import ProjectCategory

ROLE_DISPLAY_NAMES: dict[SystemRole, tuple[str, str]] = {
    SystemRole.INVESTOR: ("Investor", "Diaspora customer initiating and controlling projects."),
    SystemRole.PROFESSIONAL: ("Professional", "Verified local service provider."),
    SystemRole.PROJECT_MANAGER: ("Project Manager", "Coordinates multi-disciplinary execution."),
    SystemRole.CONTRACTOR: ("Contractor", "Executes construction or procurement deliverables."),
    SystemRole.PROPERTY_LAWYER: ("Property Lawyer", "Conducts title searches and legal opinions."),
    SystemRole.LAND_SURVEYOR: ("Land Surveyor", "Verifies beacons, boundaries, and charting."),
    SystemRole.ARCHITECT: ("Architect", "Prepares architectural designs and specifications."),
    SystemRole.ENGINEER: ("Engineer", "Prepares structural, civil, and MEP engineering designs."),
    SystemRole.QUANTITY_SURVEYOR: ("Quantity Surveyor", "Prepares and audits Bills of Quantities."),
    SystemRole.INDEPENDENT_INSPECTOR: (
        "Independent Inspector",
        "Conducts unbiased site inspections and milestone quality verification.",
    ),
    SystemRole.VERIFICATION_OFFICER: (
        "Verification Officer",
        "Reviews KYC, professional qualifications, and licence submissions.",
    ),
    SystemRole.OPERATIONS_MANAGER: ("Operations Manager", "Oversees projects, inspections, and SLAs."),
    SystemRole.FINANCE_OFFICER: ("Finance Officer", "Monitors payment workflows and reconciliation."),
    SystemRole.COMPLIANCE_OFFICER: ("Compliance Officer", "Oversees AML/KYC, NDPA, and regulatory holds."),
    SystemRole.CUSTOMER_SUPPORT: ("Customer Support", "Assists users and triages support inquiries."),
    SystemRole.ADMINISTRATOR: ("Administrator", "Manages platform operations and users."),
    SystemRole.SUPER_ADMINISTRATOR: (
        "Super Administrator",
        "Controls RBAC policies, country configurations, and global platform flags.",
    ),
    SystemRole.FAMILY_OBSERVER: (
        "Family Observer",
        "Read-only project observer explicitly invited by an Investor; zero financial or contract authority.",
    ),
}

INITIAL_NIGERIA_STATES: list[tuple[str, str]] = [
    ("LA", "Lagos"),
    ("FC", "Federal Capital Territory (Abuja)"),
    ("RI", "Rivers"),
    ("OG", "Ogun"),
    ("OY", "Oyo"),
    ("EN", "Enugu"),
    ("AN", "Anambra"),
    ("ED", "Edo"),
    ("DE", "Delta"),
    ("KD", "Kaduna"),
    ("KN", "Kano"),
]


async def seed_phase1_foundation(session: AsyncSession) -> dict[str, int]:
    """Idempotently seed the 18 initial roles, Nigeria (`NG`) config, and safety flags."""
    created_roles = 0
    existing_slugs = set((await session.scalars(select(Role.slug))).all())

    for role_enum, (display_name, description) in ROLE_DISPLAY_NAMES.items():
        if role_enum.value not in existing_slugs:
            session.add(
                Role(
                    slug=role_enum.value,
                    name=display_name,
                    description=description,
                    is_read_only=(role_enum in READ_ONLY_ROLES),
                    is_system_role=True,
                )
            )
            created_roles += 1

    ng_country = await session.scalar(select(Country).where(Country.iso_code == "NG"))
    created_country = 0
    if ng_country is None:
        ng_country = Country(
            iso_code="NG",
            name="Nigeria",
            default_currency="NGN",
            phone_dial_code="+234",
            default_timezone="Africa/Lagos",
            default_language="en",
            is_active=True,
        )
        session.add(ng_country)
        await session.flush()

        session.add(
            CountryConfiguration(
                country_id=ng_country.id,
                supported_currencies=["NGN", "USD", "GBP", "EUR"],
                payment_providers=["sandbox_partner"],
                kyc_providers=["sandbox_kyc", "manual_review"],
                property_verification_rules={
                    "accepted_title_documents": [
                        "Certificate of Occupancy (C of O)",
                        "Governor's Consent",
                        "Registered Deed of Assignment",
                        "Gazette / Excision",
                        "Court Vesting Order",
                    ],
                    "requires_independent_legal_opinion": True,
                    "requires_licensed_survey_charting": True,
                    "requires_physical_site_inspection": True,
                },
                professional_licensing_bodies=[
                    {"code": "NBA", "name": "Nigerian Bar Association"},
                    {"code": "SURCON", "name": "Surveyors Council of Nigeria"},
                    {"code": "ARCON", "name": "Architects Registration Council of Nigeria"},
                    {"code": "COREN", "name": "Council for the Regulation of Engineering in Nigeria"},
                    {"code": "NIQS", "name": "Nigerian Institute of Quantity Surveyors"},
                    {"code": "CORBON", "name": "Council of Registered Builders of Nigeria"},
                    {"code": "CAC", "name": "Corporate Affairs Commission"},
                ],
                tax_rules={"vat_rate_percent": "7.50", "currency": "NGN"},
                compliance_rules={
                    "data_protection_law": "Nigeria Data Protection Act (NDPA) 2023",
                    "non_custodial_licensed_partner_required": True,
                    "pooled_investment_prohibited": True,
                },
            )
        )

        for code, state_name in INITIAL_NIGERIA_STATES:
            session.add(State(country_id=ng_country.id, code=code, name=state_name, is_active=True))

        created_country = 1

    live_flag = await session.scalar(
        select(SystemSetting).where(SystemSetting.key == "live_payments_enabled")
    )
    if live_flag is None:
        session.add(
            SystemSetting(
                key="live_payments_enabled",
                value={"enabled": False, "reason": "Disabled pending licensed bank & legal approval"},
                description="Master guardrail preventing live fund handling prior to regulatory sign-off.",
                is_sensitive=False,
            )
        )

    default_prof_categories = [
        ("property_law", "Property & Real Estate Law", True),
        ("land_surveying", "Land & Boundary Surveying", True),
        ("architecture", "Architectural Design", True),
        ("structural_engineering", "Structural, Civil & MEP Engineering", True),
        ("quantity_surveying", "Quantity Surveying & BOQ Auditing", True),
        ("general_contracting", "Building & General Contracting", True),
        ("project_management", "Project Management", False),
        ("independent_inspection", "Independent Site Inspection", True),
        ("business_consulting", "Business Feasibility & Setup Consulting", False),
        ("procurement", "Equipment & Material Procurement", False),
    ]
    existing_cat_slugs = set((await session.scalars(select(ProfessionalCategory.slug))).all())
    created_categories = 0
    for slug, name, requires_licence in default_prof_categories:
        if slug not in existing_cat_slugs:
            session.add(
                ProfessionalCategory(
                    slug=slug,
                    name=name,
                    requires_regulatory_licence=requires_licence,
                    is_active=True,
                )
            )
            created_categories += 1

    default_project_categories = [
        (
            "land_property_acquisition",
            "Land and Property Acquisition",
            "End-to-end land/property sourcing, title due diligence, SURCON survey charting, physical site inspection, and NBA legal opinion.",
            "mvp_1",
            True,
            {
                "required_fields": ["target_land_size_sqm", "preferred_title_type", "intended_use"],
                "mandatory_verifications": ["legal_title_review", "survey_charting", "physical_inspection"],
            },
        ),
        (
            "residential_construction",
            "Residential Construction",
            "Duplexes, bungalows, apartments, and family homes with ARCON/COREN drawings, NIQS Bills of Quantities, and independent milestone inspections.",
            "mvp_2",
            True,
            {
                "required_fields": ["building_type", "bedrooms", "has_existing_titled_land"],
                "mandatory_verifications": ["independent_milestone_inspections"],
            },
        ),
        (
            "commercial_construction",
            "Commercial Construction & Warehousing",
            "Offices, retail plazas, and warehouses with full structural engineering, procurement, and milestone governance.",
            "mvp_2",
            True,
            {"required_fields": ["facility_type", "estimated_gross_floor_area_sqm"]},
        ),
        (
            "property_renovation",
            "Property Renovation & Remodelling",
            "Structural rehabilitation, roofing, MEP upgrades, and finishing of existing diaspora properties.",
            "mvp_2",
            True,
            {"required_fields": ["current_property_condition", "renovation_scope"]},
        ),
        (
            "business_establishment",
            "Business Establishment & Equipment Setup",
            "Feasibility planning, CAC coordination, facility sourcing, equipment procurement, and operational readiness checks (Post-MVP rollout).",
            "post_mvp",
            False,
            {"required_fields": ["industry_sector", "operational_model"]},
        ),
    ]
    existing_proj_cats = set((await session.scalars(select(ProjectCategory.slug))).all())
    created_project_categories = 0
    for slug, name, desc, stage, active, schema in default_project_categories:
        if slug not in existing_proj_cats:
            session.add(
                ProjectCategory(
                    slug=slug,
                    name=name,
                    description=desc,
                    mvp_stage=stage,
                    is_active=active,
                    requirements_schema=schema,
                )
            )
            created_project_categories += 1

    await session.commit()
    return {
        "roles_created": created_roles,
        "countries_created": created_country,
        "professional_categories_created": created_categories,
        "project_categories_created": created_project_categories,
    }
