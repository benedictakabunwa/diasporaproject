import { describe, expect, it } from "vitest";
import {
  addDecimalMoney,
  formatDecimalMoney,
  parseDecimalMoney,
} from "./money";
import { canAuthorizeFinancialAction, isStrictlyReadOnlyRole, SYSTEM_ROLES } from "./roles";

describe("@dph/shared-utils decimal monetary integrity", () => {
  it("avoids IEEE-754 floating-point drift (0.1 + 0.2 === 0.30 exactly)", () => {
    const a = parseDecimalMoney("0.1000", "NGN");
    const b = parseDecimalMoney("0.2000", "NGN");
    const sum = addDecimalMoney(a, b);
    expect(formatDecimalMoney(sum, 4)).toBe("₦0.3000");
    expect(formatDecimalMoney(sum, 2)).toBe("₦0.30");
  });

  it("formats multi-million NGN project budgets with grouping", () => {
    const budget = parseDecimalMoney("45750000.50", "NGN");
    expect(formatDecimalMoney(budget)).toBe("₦45,750,000.50");
  });

  it("rejects cross-currency balance mixing", () => {
    const ngn = parseDecimalMoney("1000.00", "NGN");
    const usd = parseDecimalMoney("1000.00", "USD");
    expect(() => addDecimalMoney(ngn, usd)).toThrow(/Cross-currency balance mixing prohibited/);
  });

  it("enforces 18 canonical roles and Family Observer read-only restriction", () => {
    expect(SYSTEM_ROLES.length).toBe(18);
    expect(isStrictlyReadOnlyRole("family_observer")).toBe(true);
    expect(canAuthorizeFinancialAction(["family_observer"])).toBe(false);
    expect(canAuthorizeFinancialAction(["investor"])).toBe(true);
  });
});
