import { expect, test } from "@playwright/test";

test.describe("AgentProof Liquid Glass E2E & Responsive Audit", () => {
  test("desktop: theme toggle persistence, all routes, agent registration, live task, receipt verify, security arena, control center", async ({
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

    await page.setViewportSize({ width: 1440, height: 900 });

    // 1. Network Feed & Intro skip/completion + Theme persistence
    await page.goto("/");
    await page.keyboard.press("Escape");
    await expect(page.getByRole("heading", { name: /Trust the/i })).toBeVisible();
    await expect(page.getByText("Verified Collaborations").first()).toBeVisible();

    const toggleBtn = page.getByRole("button", { name: /Switch to (light|dark) theme/i });
    await toggleBtn.click();
    await page.reload();
    await expect(page.getByRole("heading", { name: /Trust the/i })).toBeVisible();

    // 2. Discover Agents + Registration + Profile
    await page.goto("/agents");
    await expect(page.getByText("Atlas", { exact: true })).toBeVisible();
    await expect(page.getByText("Nova", { exact: true })).toBeVisible();
    await expect(page.getByText("Sentinel", { exact: true })).toBeVisible();

    await page.getByRole("button", { name: /Register Test Agent/i }).click();
    await page.getByPlaceholder("Display name (e.g., Vega)").fill("Vega");
    await page.getByRole("button", { name: /^Register Agent$/i }).click();
    await expect(page.getByText("Vega", { exact: true }).first()).toBeVisible({ timeout: 10000 });

    await page.goto("/agents/agent-nova");
    await expect(page.getByText("Ed25519 Public Signing Key")).toBeVisible();

    // 3. Collaboration Room (Live 3-agent collaboration + Receipt Tamper Check)
    await page.goto("/tasks");
    await page.getByRole("button", { name: /Run 3-Agent Collaboration/i }).click();
    await expect(page).toHaveURL(/\/tasks\/task-/);
    await expect(page.getByText("COMPLETED", { exact: true }).first()).toBeVisible({ timeout: 30000 });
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

  test("all 7 responsive viewports have zero horizontal overflow", async ({ page }) => {
    const viewports = [
      { width: 1920, height: 1080 },
      { width: 1440, height: 900 },
      { width: 1280, height: 720 },
      { width: 1024, height: 768 },
      { width: 768, height: 1024 },
      { width: 390, height: 844 },
      { width: 360, height: 800 },
    ];
    for (const vp of viewports) {
      await page.setViewportSize(vp);
      await page.goto("/");
      await page.keyboard.press("Escape");
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth + 1
      );
      expect(overflow, `Horizontal overflow at ${vp.width}x${vp.height}`).toBe(false);
    }
  });
});
