import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import type { Decision } from "../components/decision";
import { PEOPLE, type Boot, type Page, type Row, type Run, type RunDetail } from "../lib/model";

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

test("one click trains five rounds, runs five controls and reproduces the published log", async ({ page, request, baseURL }) => {
  test.setTimeout(120_000);
  const boot: Boot = await (await request.get("/api/bootstrap")).json();
  const original = boot.runs.find(r => r.kind === "training" && r.source === "reference");
  test.skip(!original, "Requires the published five-day training run");
  const problems: string[] = [];
  const writes: string[] = [];
  page.on("pageerror", error => problems.push(error.message));
  page.on("response", res => {
    if (res.status() >= 400) problems.push(res.status() + " " + res.url());
  });
  await page.route("**/*", async route => {
    const target = new URL(route.request().url());
    const method = route.request().method();
    if (target.origin === new URL(baseURL!).origin) {
      if (["GET", "HEAD"].includes(method)) return route.continue();
      if (method === "POST" && target.pathname === "/api/runs") {
        writes.push(target.pathname);
        return route.continue();
      }
    }
    problems.push("Unexpected request " + target.pathname);
    return route.abort();
  });
  await page.goto("/");
  const panel = page.getByRole("dialog");
  await page.getByRole("button", { name: "Run tests" }).click();
  await expect(panel.getByText("5 puzzles + 5 controls")).toBeVisible();
  const started = page.waitForResponse(r => r.request().method() === "POST" && r.url().endsWith("/api/runs"));
  await panel.getByRole("button", { name: "Start training" }).click();
  const { id } = await (await started).json();
  await expect(panel.getByText(/^\d+ of 30 reader plays$/)).toBeVisible();
  const replay = panel.getByRole("button", { name: "Replay result" });
  await expect(replay).toBeVisible({ timeout: 90_000 });
  await expect(panel.getByText("30 of 30 reader plays")).toBeVisible();
  await expect(panel.getByText(/^5 updates ·/)).toBeVisible();
  await expect(panel.getByRole("progressbar", { name: "Experiment completion" })).toHaveJSProperty("value", 1);
  await expect(panel.locator(".live-row").filter({ hasText: /^(Round|Control) \d/ })).toHaveCount(10);
  const fetchRun = async (key: string) => {
    const path = "/api/runs/" + key;
    const run: RunDetail = await (await request.get(path)).json();
    const rows: Page<Row> = await (await request.get(path + "/rounds?limit=5")).json();
    const log = await (await request.get(path + "/improvement.md")).text();
    return { run, rows, log };
  };
  const source = await fetchRun(original!.id);
  const local = await fetchRun(id);
  expect(local.run.status).toBe("completed");
  expect(local.run.digest).toMatch(/^[0-9a-f]{64}$/);
  expect(local.run.digest).toBe(source.run.digest);
  expect(local.rows.items).toHaveLength(5);
  expect(local.rows.items).toEqual(source.rows.items);
  expect(local.log).toEqual(source.log);
  expect(writes).toEqual(["/api/runs"]);
  await replay.click();
  await expect(page).toHaveURL(new RegExp(`#replay/${id}/5$`));
  await expect(page.getByRole("heading", { name: "Creator update" })).toBeVisible();
  expect(problems).toEqual([]);
});
