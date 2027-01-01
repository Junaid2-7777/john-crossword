import AxeBuilder from "@axe-core/playwright";
import { expect, test as base, type APIRequestContext, type Page } from "@playwright/test";
import { path as slotPath } from "../components/board";
import type { OrderAnalysis } from "../components/order-effect";
import type { Boot, Replay } from "../lib/model";

const n = (value: number) => value.toLocaleString("en-US");

async function get<T>(request: APIRequestContext, path: string): Promise<T> {
  const response = await request.get(path, { maxRedirects: 0 });
  expect(response.status(), path).toBe(200);
  return response.json();
}

const test = base.extend<{ orders: string[] }>({
  orders: async ({ context, baseURL }, runTest) => {
    const origin = new URL(baseURL!).origin;
    const issues: string[] = [], orders: string[] = [];
    context.on("weberror", event => issues.push(event.error().message));
    await context.route("**/*", route => {
      const req = route.request(), url = new URL(req.url());
      if (url.origin === origin && ["GET", "HEAD"].includes(req.method())) {
        if (url.pathname.includes("/order/")) orders.push(url.pathname);
        return route.continue();
      }
      issues.push(`Blocked ${req.method()} ${req.url()}`);
      return route.abort();
    });
    await context.routeWebSocket(/.*/, socket => {
      issues.push(`Blocked ${socket.url()}`);
      return socket.close();
    });
    await runTest(orders);
    expect(issues).toEqual([]);
  },
});

async function practice(request: APIRequestContext, position: number) {
  const boot = await get<Boot>(request, "/api/bootstrap");
  const suites = boot.runs.filter(r => r.source === "reference" && r.kind === "suite" && r.done >= position);
  const run = suites.find(r => r.config.budget === "10") ?? suites[0];
  test.skip(!run, "Requires the included practice runs");
  return { path: `/api/runs/${run.id}/rounds/${position}`, url: `/#replay/${run.id}/${position}` };
}

async function expand(page: Page, endpoint: string) {
  const response = page.waitForResponse(r => new URL(r.url()).pathname === endpoint);
  await page.locator(".order-effect summary").press("Enter");
  const payload = await response;
  expect(payload.status()).toBe(200);
  await expect(page.getByRole("slider", { name: "Clue order step" })).toBeVisible();
  return payload.json() as Promise<OrderAnalysis>;
}

test("all attainable scores replay their example guesses beside the saved attempts", async ({ page, request, orders }) => {
  const { path, url } = await practice(request, 8);
  const reader = "entertainment_fan";
  const trace = await get<Replay>(request, path);
  const recorded = trace.audits[reader].attempts;
  const endpoint = path + "/order/" + reader;
  await page.goto(url + "/" + reader);
  const panel = page.locator(".order-effect");
  const toggle = panel.locator("summary");
  await expect(toggle).toContainText("After play");
  await expect(panel).not.toHaveAttribute("open");
  expect(orders).toEqual([]);
  await page.getByRole("button", { name: /^(Play replay|Replay from start)$/ }).click();
  await expect(page.getByRole("button", { name: "Pause replay" })).toBeVisible();
  const data = await expand(page, endpoint);
  await expect(page.getByRole("button", { name: "Pause replay" })).toHaveCount(0);
  const playhead = page.getByRole("slider", { name: "Replay position" });
  const initial = await playhead.inputValue();
  expect(data.actual).toBe(trace.metrics.solved[reader]);
  expect(data.scores.reduce((sum, count) => sum + count, 0)).toBe(40_320);
  await expect(panel.locator(".order-waves strong")).toHaveText(data.waves.map(group => group.join(", ")));
  await expect(panel.locator(".order-waves")).toContainText(`${data.first_wave} correct without crossings`);
  const bars = panel.locator(".order-bars button");
  const slider = panel.getByRole("slider");
  await expect(bars).toHaveCount(9);
  await expect(bars.nth(data.ceiling)).toHaveAttribute("aria-pressed", "true");
  const heights = await bars.locator("span:first-child > i").evaluateAll(items =>
    items.map(item => parseFloat((item as HTMLElement).style.height)));
  for (const [score, count] of data.scores.entries()) {
    const bar = bars.nth(score);
    expect(heights[score]).toBeCloseTo(100 * count / Math.max(...data.scores), 3);
    await expect(bar).toHaveAccessibleName(new RegExp(`^${score} solved. ${n(count)} order`));
    if (!count) {
      await expect(bar).toBeDisabled();
      continue;
    }
    await bar.press("Enter");
    await expect(bar).toHaveAttribute("aria-pressed", "true");
    await expect(panel.getByRole("status")).toContainText(data.stops[score] ?
      `${n(data.stops[score])} of ${n(count)} reached the miss limit` : "None reached the miss limit");
    const example = data.witnesses[score];
    const letters = new Map<number, string>();
    let solved = 0;
    for (const [i, id] of example.order.entries()) {
      await slider.press(i ? "ArrowRight" : "Home");
      const attempt = example.attempts[i], actual = recorded[i];
      const word = trace.choice.words.find(w => w.id === id)!;
      const cells = slotPath(word);
      const pattern = cells.map(cell => letters.get(cell) ?? "·").join("");
      const hit = attempt?.guess === word.answer;
      if (hit) {
        solved++;
        cells.forEach((cell, j) => letters.set(cell, word.answer[j]));
      }
      const result = (guess?: string, correct?: boolean) => guess === undefined ? "Skipped" :
        correct ? "Correct" : guess ? "Miss" : "Blank";
      const table = panel.getByRole("table", { name: "Guesses at step " + (i + 1) });
      await expect(table.locator("tbody td")).toHaveText([
        id, attempt ? pattern : "—", attempt?.guess || "—", result(attempt?.guess, hit), String(solved),
        actual?.word || "—", actual?.pattern.replaceAll(".", "·") || "—", actual?.guess || "—",
        result(actual?.guess, actual?.hit), String(recorded.slice(0, i + 1).filter(m => m.hit).length),
      ]);
    }
    expect(solved).toBe(score);
  }
  await panel.getByRole("button", { name: "Recorded " + data.actual }).click();
  await expect(bars.nth(data.actual)).toHaveAttribute("aria-pressed", "true");
  await expect(playhead).toHaveValue(initial);
  await toggle.click();
  await toggle.click();
  await expect(slider).toHaveValue("8");
  const audit = await new AxeBuilder({ page }).include(".order-effect")
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(audit.violations.map(v => [v.id, v.nodes[0].target, v.nodes[0].failureSummary])).toEqual([]);
  expect(orders).toEqual([endpoint]);
});

test("changing reader or board closes the analysis and loads only on request", async ({ page, request, orders }) => {
  const { path, url } = await practice(request, 1);
  await page.goto(url);
  const panel = page.locator(".order-effect");
  const sports = path + "/order/sports_fan";
  await expand(page, sports);
  await page.locator(".reader-tabs button.current_affairs_fan").click();
  await expect(panel.locator("summary")).toContainText("Current affairs fan");
  await expect(panel).not.toHaveAttribute("open");
  expect(orders).toEqual([sports]);
  const current = path + "/order/current_affairs_fan";
  const data = await expand(page, current);
  await expect(panel.locator(".order-waves strong")).toHaveText(data.waves.map(group => group.join(", ")));
  await page.goto(url + "/control/current_affairs_fan");
  await expect(panel.locator("summary")).toContainText("Fixed control");
  await expect(panel).not.toHaveAttribute("open");
  expect(orders).toEqual([sports, current]);
  const control = path + "/control/order/current_affairs_fan";
  const fixed = await expand(page, control);
  const trace = await get<Replay>(request, path);
  expect(fixed.actual).toBe(trace.control!.metrics.solved.current_affairs_fan);
  await expect(panel.locator(".order-bars button").nth(fixed.ceiling)).toHaveAttribute("aria-pressed", "true");
  expect(orders).toEqual([sports, current, control]);
});
