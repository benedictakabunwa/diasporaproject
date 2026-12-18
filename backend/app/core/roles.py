"""Canonical Role-Based Access Control (RBAC) role definitions for DPH."""

from __future__ import annotations

from enum import Enum


class SystemRole(str, Enum):
    """All 18 foundational roles required by the DPH Access Control specification."""

    INVESTOR = "investor"
    PROFESSIONAL = "professional"
    PROJECT_MANAGER = "project_manager"
    CONTRACTOR = "contractor"
    PROPERTY_LAWYER = "property_lawyer"
    LAND_SURVEYOR = "land_surveyor"
    ARCHITECT = "architect"
    ENGINEER = "engineer"
    QUANTITY_SURVEYOR = "quantity_surveyor"
    INDEPENDENT_INSPECTOR = "independent_inspector"
    VERIFICATION_OFFICER = "verification_officer"
    OPERATIONS_MANAGER = "operations_manager"
    FINANCE_OFFICER = "finance_officer"
    COMPLIANCE_OFFICER = "compliance_officer"
    CUSTOMER_SUPPORT = "customer_support"
    ADMINISTRATOR = "administrator"
    SUPER_ADMINISTRATOR = "super_administrator"
    FAMILY_OBSERVER = "family_observer"


READ_ONLY_ROLES: frozenset[SystemRole] = frozenset({SystemRole.FAMILY_OBSERVER})

ADMIN_PORTAL_ROLES: frozenset[SystemRole] = frozenset(
    {
        SystemRole.VERIFICATION_OFFICER,
        SystemRole.OPERATIONS_MANAGER,
        SystemRole.FINANCE_OFFICER,
        SystemRole.COMPLIANCE_OFFICER,
        SystemRole.CUSTOMER_SUPPORT,
        SystemRole.ADMINISTRATOR,
        SystemRole.SUPER_ADMINISTRATOR,
    }
)
