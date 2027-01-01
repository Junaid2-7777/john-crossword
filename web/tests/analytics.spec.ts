import AxeBuilder from "@axe-core/playwright";
import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test as base, type APIRequestContext, type Page } from "@playwright/test";
import type { Overview } from "../components/results";
import { PEOPLE, TOPICS, type Boot, type Row, type Side } from "../lib/model";
import type { RateScope } from "../lib/studies";

const n = (value: number) => value.toLocaleString("en-US");
const percentage = (value: number) => `${(100 * value).toFixed(1)}%`;
async function read<T>(request: APIRequestContext, path: string): Promise<T> {
  const response = await request.get(path, { maxRedirects: 0 });
  expect(response.status(), path).toBe(200);
  return response.json();
}

const test = base.extend<{ readOnly: void }>({
  readOnly: [async ({ baseURL, context }, run) => {
    const origin = new URL(baseURL!).origin;
    const issues: string[] = [];
    context.on("weberror", event => issues.push(event.error().message));
    await context.route("**/*", route => {
      const req = route.request();
      if (new URL(req.url()).origin === origin && ["GET", "HEAD"].includes(req.method())) return route.continue();
      issues.push(`Blocked ${req.method()} ${req.url()}`);
      return route.abort();
    });
    await context.routeWebSocket(/.*/, socket => {
      issues.push(`Blocked ${socket.url()}`);
      return socket.close();
    });
    await run();
    expect(issues).toEqual([]);
  }, { auto: true }],
});

async function accessible(page: Page, selector: string) {
  const result = await new AxeBuilder({ page }).include(selector)
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(result.violations.map(v => [v.id, v.nodes[0].target, v.nodes[0].failureSummary])).toEqual([]);
}

test("paired distance and error on identical attempts stay separate for each creator", async ({ page, request }) => {
  const { experiments } = await read<Overview>(request, "/api/results");
  const references = experiments.filter(e => e.summary.matched && (e.kind !== "suite" || e.config.budget === "full"));
  expect(references.length).toBeGreaterThan(0);
  for (const exp of references) {
    const m = exp.summary.matched!;
    const { adaptive: a, control: c } = m;
    await page.goto(`/#learning/${exp.id}/2`);
    const summary = page.locator(".insights .compare");
    const forecast = summary.getByRole("group", { name: "Prediction error on the same attempts" });
    await expect(forecast).toContainText(`Same ${n(a.attempts)} attempts`);
    await expect(forecast.locator("b")).toHaveText([a.frozen_brier!.toFixed(4), a.brier.toFixed(4)]);
    await expect(summary.locator(".effect b")).toHaveText(
      m.mean_distance_delta === 0 ? "Tie" : Math.abs(m.mean_distance_delta).toFixed(3));
    await expect(summary).toContainText(a.mean_distance.toFixed(3));
    await expect(summary).toContainText(c.mean_distance.toFixed(3));
    await summary.getByText("More outcomes", { exact: true }).click();
    const loss = summary.getByRole("row").filter({ hasText: "Weighted loss" });
    await expect(loss.getByRole("cell")).toHaveText([a.loss.toFixed(3), c.loss.toFixed(3)]);
    const own = summary.getByRole("row").filter({ hasText: "Error on own puzzles" });
    await expect(own.getByRole("cell")).toHaveText([a.brier.toFixed(4), c.brier.toFixed(4)]);
    await accessible(page, ".insights .compare");
    await page.goto("about:blank");
  }
});

test("news volume charts the full archive and fetches an edition only on release", async ({ page, request }) => {
  const boot = await read<Boot>(request, "/api/bootstrap");
  const days = boot.library.editions;
  test.skip(days.length < 2 || !boot.default_run || !boot.position, "Requires a replay and multiple editions");
  const prefix = `#news/${boot.default_run}/${boot.position}/`;
  await page.goto("/" + prefix + days[0].date);
  const chart = page.getByRole("region", { name: "Articles by edition and topic" });
  const slider = chart.getByRole("slider", { name: "Browse news editions" });
  await expect(slider).toBeVisible();
  const last = days.length - 1;
  const heights = await chart.locator(".volume-bars i").evaluateAll(nodes =>
    nodes.map(node => parseFloat((node as HTMLElement).style.height)));
  const peak = Math.max(...days.map(day => day.articles));
  expect(heights).toHaveLength(days.length * TOPICS.length);
  // Chromium serializes a percentage with six significant figures.
  days.flatMap(day => TOPICS.map(topic => day.counts[topic] || 0)).forEach((count, i) =>
    expect(heights[i]).toBeCloseTo(count * 100 / peak, 3));

  await slider.press("End");
  await expect(page).toHaveURL(url => url.hash === prefix + days[last].date);
  await expect(slider).toBeFocused();
  await expect(chart.locator("dd")).toHaveText(TOPICS.map(topic => n(days[last].counts[topic] || 0)));
  const requests: string[] = [];
  page.on("request", req => {
    const path = new URL(req.url()).pathname;
    if (path.startsWith("/api/news/")) requests.push(path);
  });
  const rect = (await slider.boundingBox())!;
  const y = rect.y + rect.height / 2;
  await page.mouse.move(rect.x + rect.width - 8, y);
  await page.mouse.down();
  await page.mouse.move(rect.x + 8, y, { steps: days.length });
  await expect(slider).toHaveValue("0");
  await expect(chart.locator("dd")).toHaveText(TOPICS.map(topic => n(days[0].counts[topic] || 0)));
  await expect(page).toHaveURL(url => url.hash === prefix + days[last].date);
  const first = "/api/news/" + days[0].date;
  expect(requests).not.toContain(first);
  await page.mouse.up();
  await expect(page).toHaveURL(url => url.hash === prefix + days[0].date);
  await expect.poll(() => requests.filter(path => path !== "/api/news/" + days[last].date)).toEqual([first]);
  await expect(page.locator(".story").first()).toBeVisible();
  await accessible(page, ".editions");
});

test("observed score counts, pinned buckets and round previews follow the saved pairs", async ({ page, request }) => {
  const overview = await read<Overview>(request, "/api/results");
  const suite = overview.experiments.find(e => e.kind === "suite" && (e.summary.rounds?.length || 0) > 1);
  test.skip(!suite, "Requires a saved benchmark");
  const { id, summary } = suite!;
  const rounds = summary.rounds!.filter(r => r.pairs);
  await page.goto(`/#learning/${id}/1`);
  const plot = page.getByRole("region", { name: "Observed score distribution" });
  const slider = plot.getByRole("slider", { name: "Score distribution round" });
  const bars = plot.getByRole("group", { name: "Correct entries out of eight" }).getByRole("button");
  await expect(bars).toHaveCount(9);
  const scale = await plot.locator(".observed-key > div").textContent();
  const check = async (a: Side, c: Side, score?: number) => {
    const share = (side: Side) => percentage((score === undefined ? side.in_band : side.solved_histogram[score]) / side.plays);
    await expect(plot.locator("dd b")).toHaveText([share(a), share(c)]);
    expect(await plot.locator(".observed-key > div").textContent()).toBe(scale);
    for (let i = 0; i <= 8; i++) {
      const count = (s: Side) => `${n(s.solved_histogram[i])} (${percentage(s.solved_histogram[i] / s.plays)}).`;
      await expect(bars.nth(i)).toHaveAccessibleName(`${i} solved. Learning ${count(a)} Control ${count(c)}`);
    }
  };
  for (const [index, round] of rounds.entries()) {
    await slider.press(index ? "ArrowRight" : "Home");
    await expect(slider).toHaveAttribute("aria-valuetext", "Round " + round.round);
    await check(round.adaptive, round.control);
  }
  await bars.nth(7).click();
  await plot.getByRole("button", { name: "Rounds 2–5" }).click();
  await check(summary.matched!.adaptive, summary.matched!.control, 7);
  await plot.getByRole("button", { name: "5–6 target" }).click();
  await plot.getByRole("button", { name: "All rounds" }).click();
  await check(summary.adaptive!, summary.control!);
  await expect(page).toHaveURL(url => url.hash === `#learning/${id}/1`);
  const second = page.locator(".plot-axis button").nth(1);
  await second.focus();
  await expect(page.locator(".legend b")).toHaveText(
    [rounds[1].adaptive, rounds[1].control].map(side => side.mean_distance.toFixed(3)));
  await accessible(page, ".learning-body");
  await second.press("Enter");
  await expect(page).toHaveURL(url => url.hash === `#learning/${id}/2`);
});

test("calibration plots populated groups from each forecast on the learning puzzles", async ({ page, request }) => {
  const overview = await read<Overview>(request, "/api/results");
  const run = overview.experiments.find(e => e.kind === "suite" && e.summary.calibration?.frozen);
  test.skip(!run, "Requires both forecasts on the recorded attempts");
  await page.goto(`/#learning/${run!.id}/1`);
  await page.getByText("Calibration of attempted entries", { exact: true }).click();
  const panel = page.locator(".calibration");
  for (const [key, label] of [["adaptive", "Updated rates"], ["frozen", "Initial rates"]] as const) {
    const data = run!.summary.calibration![key]!;
    const bins = data.bins.filter(bin => bin.attempts);
    await panel.getByRole("button", { name: label }).click();
    await expect(panel.locator("tbody td")).toHaveText(bins.flatMap(bin =>
      [n(bin.attempts), percentage(bin.mean_probability!), percentage(bin.hit_rate!)]));
    const positions = await panel.locator("svg").evaluate(svg => {
      const axis = svg.querySelector<SVGLineElement>(".agreement")!;
      const x = axis.x1.baseVal.value, y = axis.y1.baseVal.value;
      return [...svg.querySelectorAll("circle")].map(point => [
        (point.cx.baseVal.value - x) / (axis.x2.baseVal.value - x),
        (point.cy.baseVal.value - y) / (axis.y2.baseVal.value - y),
      ]);
    });
    expect(positions).toHaveLength(bins.length);
    bins.forEach((bin, i) => {
      expect(positions[i][0]).toBeCloseTo(bin.mean_probability!, 5);
      expect(positions[i][1]).toBeCloseTo(bin.hit_rate!, 5);
    });
    await panel.locator("tbody button").first().press("Enter");
    await expect(panel.locator("circle").first()).toHaveClass("chosen");
    await expect(panel.getByRole("status")).toContainText(`${n(bins[0].hits)} hit`);
    // Clicking the observed percentage should select the same row as its range label.
    const observed = panel.locator("tbody td").last();
    await observed.scrollIntoViewIfNeeded();
    const cell = (await observed.boundingBox())!;
    await page.mouse.click(cell.x + cell.width / 2, cell.y + cell.height / 2);
    await expect(panel.locator("circle").last()).toHaveClass("chosen");
  }
  await accessible(page, ".calibration");
});

test("paired reader scores follow the selected trial and open the exact control replay", async ({ page, request }) => {
  const boot = await read<Boot>(request, "/api/bootstrap");
  const run = boot.runs.find(r => r.source === "reference" && r.kind === "suite" && r.done >= 10) ??
    boot.runs.find(r => r.source === "reference" && r.kind === "training");
  test.skip(!run, "Requires a paired sequence");
  const id = run!.id;
  const offset = run!.kind === "suite" ? 5 : 0;
  const { items } = await read<{ items: Row[] }>(request, `/api/runs/${id}/rounds?offset=${offset}&limit=5`);
  const first = items[0].position;
  await page.goto(`/#learning/${id}/${first}`);
  await page.getByRole("group", { name: "Learning comparison" }).getByRole("button", { name: "By reader" }).click();
  const slider = page.getByRole("slider", { name: "Compare reader scores" });
  const table = page.getByRole("table", { name: "Reader scores and replay links" });
  for (const [index, row] of items.entries()) {
    await slider.press(index ? "ArrowRight" : "Home");
    await expect(page.locator(".legend b")).toHaveText([row.distance, row.distance - row.delta!].map(v => v.toFixed(3)));
    for (const who of PEOPLE) {
      const path = `#replay/${id}/${row.position}/`;
      await expect(table.locator(`a[href="${path}control/${who}"]`)).toContainText(`${row.control_scores![who]} solved`);
      await expect(table.locator(`a[href="${path}${who}"]`)).toContainText(`${row.scores[who]} solved`);
    }
  }
  await page.locator(".plot-axis button").nth(1).click();
  await expect(slider).toHaveValue("2");
  await expect(page).toHaveURL(url => url.hash === `#learning/${id}/${first}`);
  await accessible(page, ".insights");
  await table.locator("a[href$='/control/current_affairs_fan']").click();
  await expect(page).toHaveURL(url => url.hash === `#replay/${id}/${items[1].position}/control/current_affairs_fan`);
  await expect(page.getByRole("heading", { name: "Fixed control" })).toBeVisible();
  await expect(page.locator(".reader-tabs [aria-pressed=true]")).toContainText("Current affairs");
});

test("reading budgets use the selected round for all three metrics and their links", async ({ page, request }) => {
  const overview = await read<Overview>(request, "/api/results");
  const suites = overview.experiments.filter(exp => exp.kind === "suite");
  test.skip(!suites.length || suites.some(s => !s.summary.rounds?.length), "Requires round aggregates");
  await page.goto("/");
  await page.getByRole("button", { name: "Study results", exact: true }).click();
  const sheet = page.getByRole("dialog", { name: "Study results" });
  await expect(sheet.locator(".study")).toBeVisible();
  const benchmarks = sheet.getByRole("button", { name: "Benchmarks", exact: true });
  if (await benchmarks.count()) await benchmarks.click();
  await sheet.getByRole("button", { name: "By round" }).click();
  const slider = sheet.getByRole("slider", { name: "Reading budget round" });
  await slider.press("Home");
  await slider.press("ArrowRight");
  for (const metric of ["Distance", "All three", "Prediction error"]) {
    await sheet.getByRole("button", { name: metric, exact: true }).click();
    for (const { id, summary } of suites) {
      const pair = summary.rounds!.find(row => row.round === 2)!;
      const block = sheet.locator(".budget-group").filter({ has: page.locator(`a[href="#learning/${id}/2"]`) });
      await expect(block.locator(".budget-row b")).toHaveText([pair.adaptive, pair.control].map((side, i) =>
        metric === "Distance" ? side.mean_distance.toFixed(4) : metric === "All three" ?
          percentage(side.all_in_band / pair.pairs) : (i ? pair.adaptive.frozen_brier! : side.brier).toFixed(4)));
    }
  }
  await accessible(page, "dialog");
});

test("all 32 rate settings re-sort correctly for every reader and practice date", async ({ page, request }) => {
  test.setTimeout(90_000);
  const overview = await read<Overview>(request, "/api/results");
  const rates = overview.studies?.rates;
  if (existsSync(resolve("..", "docs", "build", "study_index.json"))) {
    expect(overview.studies?.orders).toBeDefined();
    expect(overview.studies?.sequence).toBeDefined();
    expect(rates?.first_alternative).toBeGreaterThan(0);
  }
  test.skip(!rates, "Requires the published five-rate study");
  await page.goto("/");
  await page.getByRole("button", { name: "Study results", exact: true }).click();
  const sheet = page.getByRole("dialog", { name: "Study results" });
  await sheet.getByRole("button", { name: "Studies", exact: true }).click();
  await sheet.getByRole("button", { name: "Five rates" }).click();
  const slider = sheet.getByRole("slider", { name: "Rate setting by mean distance" });
  const switches = sheet.getByRole("switch");
  const verify = async (scope: RateScope) => {
    const sorted = scope.masks.map((row, i) => ({ distance: row.distance, mask: i }))
      .sort((a, b) => a.distance - b.distance || a.mask - b.mask);
    for (const [index, row] of sorted.entries()) {
      await slider.press(index ? "ArrowRight" : "Home");
      await expect(sheet.locator(".study-delta b").nth(1)).toHaveText((row.distance / scope.plays).toFixed(4));
      const selected = await switches.evaluateAll(items =>
        items.reduce((mask, el, i) => el.getAttribute("aria-checked") === "true" ? mask | (1 << i) : mask, 0));
      expect(selected).toBe(row.mask);
    }
    await sheet.getByRole("button", { name: "None", exact: true }).click();
    await expect(slider).toHaveValue(String(sorted.findIndex(row => row.mask === 0) + 1));
  };
  await verify(rates!.overall);
  const filters = sheet.getByRole("combobox", { name: "Decisions to compare" });
  const groups = { ...rates!.readers, ...rates!.dates };
  await expect(filters.locator("option")).toHaveCount(Object.keys(groups).length + 1);
  for (const [value, scope] of Object.entries(groups)) {
    await test.step(value, async () => {
      await filters.selectOption(value);
      await verify(scope);
    });
  }
  await accessible(page, "dialog");
});
