import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  // Locally reuse installed Chrome (no browser download); CI runs `npx playwright install chromium`.
  use: { baseURL: "http://localhost:3200", channel: process.env.CI ? undefined : "chrome" },
  webServer: { command: "npm run build && npx next start -p 3200", url: "http://localhost:3200", reuseExistingServer: !process.env.CI, timeout: 180_000 },
});
