import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import type { SequenceRow, SequenceStudy } from "../lib/studies";

// Synthetic schedules exercise improvement, deterioration and ties without using a saved study.
function curve(schedules: number, tenths: number[], individual = false): SequenceRow[] {
  const cases = individual ? schedules : schedules * 3;
  return tenths.map((value, updates) => {
    const outside = value * cases / 10;
    const diff = updates ? (value - tenths[updates - 1]) * schedules / 10 : 0;
    return {
      updates, schedules, reader_cases: cases, distance_sum: outside, distance: value / 10,
      joint: schedules - value * schedules / 10, below: outside / 2, in_band: cases - outside,
      above: outside / 2, skipped: outside / 4, changed: Math.abs(diff), closer: Math.max(0, -diff),
      tied: updates ? schedules - Math.abs(diff) : 0, worse: Math.max(0, diff),
    };
  });
}
const study: SequenceStudy = {
  schedules: 151_200, prefix_positions: 187_300, scored_positions: 907_200,
  distinct_boards: 100, actual_plays: 300, actual_attempts: 2200,
  overall: curve(151_200, [8, 6, 7, 4, 4, 3]),
  dates: { "2001-12-11": curve(15_120, [3, 4, 5, 6, 7, 8]) },
  readers: {
    sports_fan: curve(151_200, [6, 5, 4, 4, 6, 6], true),
    entertainment_fan: curve(151_200, [7, 5, 5, 3, 4, 3], true),
    current_affairs_fan: curve(151_200, [0, 0, 0, 0, 0, 0], true),
  },
  order_effect: { groups: 1260, orders_per_group: 120, choice_changed: 630, scores_changed: 315,
    joint_changed: 126, mean_range: .25, max_range: 1 },
};

async function openDates(page: Page, base: string, sequence?: SequenceStudy) {
  const origin = new URL(base).origin;
  const runs = [{ id: "sample", source: "reference", unavailable: true }];
  const day = "2001-12-11";
  const result = { mean_distance: 1, joint: 0, puzzles: 1 };
  const band = { below: 1, in_band: 1, above: 1, mean_distance: 1 };
  const impact = { adaptive: band, control: band, plays: 3, mean_distance_delta: 0 };
  const studies = {
    sequence, digest: "synthetic-index",
    breakdown: { dates: { [day]: impact }, without_date_range: [0, 0],
      overall: { ...impact, pairs: 1, joint_gained: 0, joint_lost: 0 } },
    ten: {
      trials: 1, actual_plays: 1, actual_attempts: 8, unique_puzzles: 1, unique_answer_sets: 1,
      arms: { A: "First", B: "Second" }, days_7_10: { A: result, B: result },
      by_date: { [day]: { A: result, B: result } },
      contrasts: { AB: { pairs: 1, closer: 0, worse: 0, tie: 1, mean_distance_delta: 0,
        by_date: { [day]: { pairs: 1, mean_distance_delta: 0 } } } },
    },
  };
  const responses: Record<string, object> = {
    "/api/bootstrap": { runs, default_run: "sample", position: 1, library: { editions: [], credit: { license: "#" } } },
    "/api/runs": { items: runs, live: null },
    "/api/results": { experiments: [], files: ["experiment.json"], studies },
  };
  await page.route("**/*", route => {
    const req = route.request(), url = new URL(req.url());
    if (url.origin !== origin || req.method() !== "GET") return route.abort();
    if (!url.pathname.startsWith("/api/")) return route.continue();
    const json = responses[url.pathname];
    return json ? route.fulfill({ json }) : route.abort();
  });
  await page.goto("/#replay/sample/1");
  await page.getByRole("button", { name: "Study results", exact: true }).click();
  await page.getByRole("button", { name: "Studies", exact: true }).click();
  const menu = page.getByRole("group", { name: "Practice study" });
  await expect(menu.getByRole("button")).toHaveCount(6);
  await menu.getByRole("button", { name: "By date" }).click();
  await expect(page.getByRole("heading", { name: "Where did learning help?" })).toBeVisible();
}

test("the learning curve compares checkpoints on the same schedules, including worse steps", async ({ page, baseURL }) => {
  await openDates(page, baseURL!, study);
  await page.getByRole("button", { name: "Learning curve" }).click();
  const panel = page.locator(".sequence-study");
  const total = panel.locator(".study-delta b");
  const slider = panel.getByRole("slider", { name: "Number of training updates" });
  const selected = panel.locator(".sequence-step");
  await expect(total).toHaveText(["0.80000", "0.30000", "-0.50000"]);
  await expect(slider).toHaveValue("5");
  await expect(panel.locator(".sequence-point b")).toHaveText(study.overall.map(row => row.distance.toFixed(4)));
  const points = await panel.locator("polyline").evaluate(line =>
    Array.from((line as SVGPolylineElement).points, point => [point.x, point.y]));
  expect(points.map(point => point[0])).toEqual([0, 1, 2, 3, 4, 5]);
  study.overall.forEach((row, i) => expect(points[i][1]).toBeCloseTo(100 * (1 - row.distance / .8), 4));
  const point = panel.locator(".sequence-point").nth(2);
  await point.scrollIntoViewIfNeeded();
  const bounds = (await point.boundingBox())!;
  await page.mouse.click(bounds.x + bounds.width / 2, bounds.y + bounds.height / 2);
  await expect(slider).toHaveValue("2");
  await panel.getByText("Scores and untried entries", { exact: true }).click();
  const n = (v: number) => v.toLocaleString("en-US");
  for (const row of study.overall) {
    await slider.press(row.updates ? "ArrowRight" : "Home");
    await expect(slider).toHaveValue(String(row.updates));
    await expect(selected.getByRole("heading")).toContainText(row.distance.toFixed(5));
    await expect(selected).toContainText(n(row.joint) + " schedules");
    await expect(panel.locator("tr[aria-current] td")).toHaveText([row.below, row.in_band, row.above, row.skipped].map(n));
    if (row.updates === 0) {
      await expect(selected).toContainText("Fixed creator");
      await expect(selected.locator(".pair-bar")).toHaveCount(0);
    } else {
      await expect(selected.locator(".pair-key span")).toHaveText([
        n(row.closer) + " closer", n(row.tied) + " tied", n(row.worse) + " farther",
      ]);
    }
    if (row.updates === 2) await expect(selected.locator(".worse")).toContainText("+0.10000");
  }
  await expect(panel.locator(".sequence-order-row b")).toHaveText(["630", "315", "126"]);
  const filter = panel.getByRole("combobox");
  await filter.selectOption("2001-12-11");
  await expect(total).toHaveText(["0.30000", "0.80000", "+0.50000"]);
  await expect(selected).toContainText("All three readers");
  await filter.selectOption("sports_fan");
  await expect(total).toHaveText(["0.60000", "0.60000", "0.00000"]);
  await expect(selected).toContainText("This reader");
  await filter.selectOption("current_affairs_fan");
  await expect(panel.locator(".sequence-plot polyline")).not.toHaveAttribute("points", /NaN|Infinity/);
  await expect(panel.locator(".sequence-order-row b")).toHaveText(["630", "315", "126"]);
  await page.getByText("Check this study", { exact: true }).click();
  await expect(page.getByText("python -B -m tools.sequence_study --check", { exact: true })).toBeVisible();
  const audit = await new AxeBuilder({ page }).include("dialog")
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(audit.violations.map(v => [v.id, v.nodes[0].target, v.nodes[0].failureSummary])).toEqual([]);
  await page.getByRole("button", { name: "Paired scores", exact: true }).click();
  await expect(panel).toHaveCount(0);
});

test("the existing paired study stays available without the optional curve", async ({ page, baseURL }) => {
  await openDates(page, baseURL!);
  await expect(page.getByRole("group", { name: "Practice date comparison" })).toHaveCount(0);
});
