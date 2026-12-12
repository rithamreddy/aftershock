import { expect, test } from "@playwright/test";

test("judge path: open demo, see labeled facts, run illustrative scenario, get checklist", async ({ page }) => {
  await page.goto("/");
  await page.getByTestId("open-demo").click();

  await expect(page.getByTestId("building-card")).toBeVisible();
  const rows = page.getByTestId("fact-row");
  expect(await rows.count()).toBeGreaterThanOrEqual(3);
  for (const row of await rows.all()) {
    await expect(row.getByTestId("status-badge")).toHaveText(/Documented|Estimated|Assumed|Unknown/);
  }

  await expect(page.getByTestId("illustrative-label")).toContainText("Illustrative model output");
  await page.getByTestId("compare-toggle").check();
  await page.getByTestId("play").click();
  await expect(page.getByTestId("play")).toHaveText("Pause");

  await expect(page.getByTestId("checklist").locator("li").first()).toBeVisible();
  await expect(page.locator("body")).not.toContainText(/\b(is safe|is unsafe|will collapse|will fail)\b/i);
});
