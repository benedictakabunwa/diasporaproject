/**
 * Canonical 18 RBAC roles and Family Observer read-only UI guardrails.
 * NOTE: Backend API always enforces authoritative RBAC; UI helpers exist solely for UX clarity.
 */

export const SYSTEM_ROLES = [
  "investor",
  "professional",
  "project_manager",
  "contractor",
  "property_lawyer",
  "land_surveyor",
  "architect",
  "engineer",
  "quantity_surveyor",
  "independent_inspector",
  "verification_officer",
  "operations_manager",
  "finance_officer",
  "compliance_officer",
  "customer_support",
  "administrator",
  "super_administrator",
  "family_observer",
] as const;

export type SystemRole = (typeof SYSTEM_ROLES)[number];

export function isStrictlyReadOnlyRole(role: SystemRole): boolean {
  return role === "family_observer";
}

export function canAuthorizeFinancialAction(roles: readonly SystemRole[]): boolean {
  if (roles.length === 0) return false;
  if (roles.every((r) => r === "family_observer")) return false;
  return roles.includes("investor") || roles.includes("finance_officer");
}
