import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import type { Decision } from "../components/decision";
import { PEOPLE, type Run } from "../lib/model";

// The Playwright config supplies a disposable home and one worker.
test("pause, save, resume and inspect a real paired benchmark", async ({ page, request, baseURL }) => {
  test.setTimeout(90_000);
  const problems: string[] = [];
  const controls: string[] = [];
  page.on("pageerror", error => problems.push(error.message));
  page.on("response", reply => {
    if (reply.status() >= 400) problems.push(`${reply.status()} ${reply.url()}`);
  });
  await page.route("**/*", async route => {
    const url = new URL(route.request().url());
    const method = route.request().method();
    if (url.origin === new URL(baseURL!).origin) {
      if (method === "GET" || method === "HEAD") return route.continue();
      if (method === "POST" && /^\/api\/runs(?:\/run-[a-f0-9]+\/(?:pause|cancel|resume))?$/.test(url.pathname)) {
        controls.push(url.pathname);
        return route.continue();
      }
    }
    problems.push(`Unexpected request ${url}`);
    return route.abort();
  });
  await page.goto("/");
  const panel = page.getByRole("dialog");
  const button = (name: string) => panel.getByRole("button", { name, exact: true });
  await page.getByRole("button", { name: "Run tests" }).click();
  await button("Benchmark").click();
  const count = panel.getByRole("spinbutton", { name: "Five-round trials" });
  await count.fill("100001");
  await expect(button("Run benchmark")).toBeDisabled();
  await button("10,000").click();
  await expect(panel.getByText("50,000 puzzles + 50,000 controls")).toBeVisible();
  await count.fill("20");
  await panel.getByRole("combobox", { name: "Practice dates" }).selectOption("2026-12-11");
  await panel.getByText("Sampling settings", { exact: true }).click();
  await panel.getByRole("spinbutton", { name: "Seed" }).fill("31");
  await expect(panel.getByText("100 puzzles + 100 controls")).toBeVisible();
  const accepted = page.waitForResponse(r => r.request().method() === "POST" && r.url().endsWith("/api/runs"));
  await button("Run benchmark").click();
  const { id } = await (await accepted).json();
  const root = `/api/runs/${id}`;
  await button("Pause").click();
  await expect(button("Resume")).toBeEnabled({ timeout: 20_000 });
  const stopped: Run = await (await request.get(root)).json();
  expect(stopped.status).toBe("paused");
  expect(stopped.config.seed).toBe(31);
  expect(stopped.total).toBe(100);
  await button("Stop and save").click();
  await button("Resume saved run").click();
  await expect(button("Replay result")).toBeVisible({ timeout: 40_000 });
  await expect(panel.getByText("100 of 100 puzzles")).toBeVisible();
  await button("Replay result").click();
  await expect(page).toHaveURL(new RegExp(`#replay/${id}/100$`));
  const run: Run = await (await request.get(root)).json();
  expect(run.status).toBe("completed");
  expect(run.done).toBe(100);
  const captured = page.waitForResponse(r => r.url().endsWith("/rounds/100/rates"));
  await page.getByRole("button", { name: "Try the rates" }).click();
  const values: Decision = await (await captured).json();
  expect(values.picks).toHaveLength(32);
  const verify = async (mask: number) => {
    const target = values.picks[mask];
    await expect(panel.locator(".decision-result")).toContainText(target.loss.toFixed(4));
    await expect(panel.locator(".decision-reader b")).toHaveText(PEOPLE.map(p => target.expected[p].toFixed(2)));
    await expect(panel.locator(".mini-grid")).toHaveText(values.boards[target.id].grid.join("").replaceAll("#",""));
  };
  await verify(values.enabled);
  await button("Initial").click();
  await verify(0);
  let mask = 0;
  for (let i = 0; i < values.groups.length; i++) {
    const control = panel.getByRole("switch").nth(i);
    if (!(values.enabled & 1 << i)) {
      await expect(control).toBeDisabled();
      continue;
    }
    await control.click();
    await expect(control).toBeChecked();
    mask |= 1 << i;
    await verify(mask);
  }
  await panel.getByText("See all eight clues", { exact: true }).click();
  await expect(panel.locator(".decision-words li")).toHaveCount(8);
  await page.setViewportSize({ width: 360, height: 780 });
  await page.evaluate(() => document.fonts.ready);
  expect(await panel.locator(".sheet-body").evaluate(el => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(1);
  const a11y = await new AxeBuilder({ page }).include("dialog[open]")
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(a11y.violations.map(v => [v.id, v.nodes[0].failureSummary])).toEqual([]);
  await page.keyboard.press("Escape");
  await expect(panel).toHaveCount(0);
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Learning" }).click();
  await page.getByRole("button", { name: "Try the rates" }).click();
  await verify(values.enabled);
  expect(controls).toEqual(["/api/runs", root+"/pause", root+"/cancel", root+"/resume"]);
  const after: Run = await (await request.get(root)).json();
  expect([after.plays, after.attempts, after.done]).toEqual([run.plays, run.attempts, run.done]);
  expect(problems).toEqual([]);
});
