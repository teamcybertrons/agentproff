import { expect, test } from "@playwright/test";

test.describe("AgentProof Full UI & Responsive Audit", () => {
  test("desktop: all routes, agent registration, live task, receipt verify, security arena, control center", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    const failedResponses: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("response", (res) => {
      if (res.status() >= 400) {
        failedResponses.push(`${res.status()} ${res.url()}`);
      }
    });

    await page.setViewportSize({ width: 1280, height: 800 });

    // 1. Network Feed
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Network Feed" })).toBeVisible();
    await expect(page.getByText("ollama")).toBeVisible();

    // 2. Discover Agents + Registration + Profile
    await page.goto("/agents");
    await expect(page.getByText("Atlas", { exact: true })).toBeVisible();
    await expect(page.getByText("Nova", { exact: true })).toBeVisible();
    await expect(page.getByText("Sentinel", { exact: true })).toBeVisible();

    await page.getByRole("button", { name: /Register Test Agent/i }).click();
    await page.getByPlaceholder("Display name (e.g., Vega)").fill("Vega");
    await page.getByRole("button", { name: /^Register Agent$/i }).click();
    await expect(page.getByText("Vega", { exact: true })).toBeVisible({ timeout: 10000 });

    await page.goto("/agents/agent-nova");
    await expect(page.getByText("Ed25519 Public Signing Key")).toBeVisible();

    // 3. Collaboration Room (Live Ollama 3-agent collaboration + Receipt Tamper Check)
    await page.goto("/tasks");
    await page.getByRole("button", { name: /Run 3-Agent Collaboration/i }).click();
    await expect(page).toHaveURL(/\/tasks\/task-/);
    await expect(page.getByText("COMPLETED", { exact: true })).toBeVisible({ timeout: 30000 });
    await expect(page.getByText("Proof of Collaboration Receipt")).toBeVisible();

    await page.getByRole("button", { name: /Verify Authentic Receipt/i }).click();
    await expect(page.getByText(/"valid": true/)).toBeVisible();
    await page.getByRole("button", { name: /Simulate Tamper Check/i }).click();
    await expect(page.getByText(/"tamper_detected": true/)).toBeVisible();

    // 4. Network Graph
    await page.goto("/network");
    await expect(page.getByRole("heading", { name: "Agent Network Graph" })).toBeVisible();

    // 5. Security Arena (All 3 Attacks + Reset)
    await page.goto("/security");
    await page.getByRole("button", { name: /Run Impersonation/i }).click();
    await expect(page.getByText("BLOCKED").first()).toBeVisible({ timeout: 10000 });
    await page.getByRole("button", { name: /Run Fake Reviews/i }).click();
    await page.getByRole("button", { name: /Run Bad Work/i }).click();
    await page.getByRole("button", { name: /Reset Attack Fixtures/i }).click();

    // 6. Human Control Center
    await page.goto("/control");
    await expect(page.getByRole("heading", { name: "Human Control Center" })).toBeVisible();

    expect(consoleErrors).toEqual([]);
    expect(failedResponses).toEqual([]);
  });

  test("tablet and mobile responsive layouts remain usable", async ({ page }) => {
    for (const vp of [
      { width: 768, height: 1024 },
      { width: 390, height: 844 },
    ]) {
      await page.setViewportSize(vp);
      await page.goto("/");
      await expect(page.getByRole("heading", { name: "Network Feed" })).toBeVisible();
      await page.goto("/security");
      await expect(page.getByRole("heading", { name: "Security Arena" })).toBeVisible();
    }
  });
});
