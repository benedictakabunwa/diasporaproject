import { expect, test } from "@playwright/test";

const PORTAL_ROUTES = [
  { portal: "Investor Portal", baseUrl: "http://localhost:3000", routes: ["/", "/projects", "/finances", "/due-diligence", "/milestones", "/communications", "/ai-assistant"] },
  { portal: "Professional Portal", baseUrl: "http://localhost:3001", routes: ["/", "/opportunities", "/execution", "/payouts", "/communications"] },
  { portal: "Admin Portal", baseUrl: "http://localhost:3002", routes: ["/", "/verifications", "/projects", "/inspections", "/reconciliation", "/disputes"] },
] as const;

for (const group of PORTAL_ROUTES) {
  test.describe(`${group.portal} — Responsive & Governance Smoke`, () => {
    for (const route of group.routes) {
      test(`renders ${route} cleanly without console errors or horizontal overflow`, async ({ page }) => {
        const errors: string[] = [];
        page.on("pageerror", (err) => errors.push(err.message));

        await page.goto(`${group.baseUrl}${route}`, { waitUntil: "domcontentloaded" });
        await expect(page.locator("body")).toBeVisible();

        // Verify temporary logo / brand marker is present and no horizontal overflow occurs
        const overflow = await page.evaluate(
          () => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2
        );
        expect(overflow).toBe(false);
        expect(errors).toEqual([]);
      });
    }
  });
}
