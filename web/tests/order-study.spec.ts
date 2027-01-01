import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import type { OrderScope, OrderStudy } from "../lib/studies";

// These invented counts live only in the browser test. No report or replay is opened.
const permutations = 40_320;
function sample(pairs: number, oneReader = false, chance = .5): OrderScope {
  const cases = pairs * (oneReader ? 1 : 3);
  const count = cases * permutations;
  const common = { uniform_stop_rate: 0, uniform_early_stop_rate: 0, uniform_mean_untried: 0 };
  return {
    pairs, reader_cases: cases, actual_delta: -.5, uniform_delta: .25 - chance,
    fixed: {
      ...common,
      actual_histogram: [0, 0, 0, 0, cases / 2, cases / 2, 0, 0, 0],
      score_histogram: [0, 0, 0, 0, .75 * count, .25 * count, 0, 0, 0],
      actual_distance: .5, uniform_distance: .75, actual_joint: pairs / 2, joint_possible: pairs / 2,
      // Half of the boards are impossible. On the other half each reader succeeds half the time.
      uniform_joint_rate: oneReader ? .25 : .0625,
      no_order: cases / 2, low: cases / 2, high: 0, every_order: 0, order_dependent: cases / 2,
      first_wave: cases * 4, crossing_hits: cases / 2, ceiling_hits: cases * 4.5, actual_hits: cases * 4.5, gap_to_max: 0,
    },
    learning: {
      ...common,
      actual_histogram: [0, 0, 0, 0, 0, 0, cases, 0, 0],
      score_histogram: [0, 0, 0, 0, 0, 0, count * chance, count * (1 - chance), 0],
      actual_distance: 0, uniform_distance: 1 - chance, actual_joint: pairs, joint_possible: pairs,
      uniform_joint_rate: chance ** (oneReader ? 1 : 3),
      no_order: 0, low: 0, high: 0, every_order: 0, order_dependent: cases,
      first_wave: cases * 6, crossing_hits: cases, ceiling_hits: cases * 7, actual_hits: cases * 6, gap_to_max: cases,
    },
  };
}
const orders: OrderStudy = {
  digest: "synthetic-order-id", orders_per_reader: permutations, trials: 10_000, distinct_boards: 100,
  overall: sample(40_000), dates: { "2001-01-02": sample(5_000, false, .125) },
  readers: { sports_fan: sample(40_000, true), entertainment_fan: sample(40_000, true),
    current_affairs_fan: sample(40_000, true) },
};

async function openStudies(page: Page, base: string, report?: OrderStudy) {
  const origin = new URL(base).origin;
  const runs = [{ id: "sample", source: "reference", unavailable: true }];
  const result = { mean_distance: 1, joint: 0, puzzles: 1 };
  const day = "2001-01-02";
  const example = { clue: "Example", score: 1, attempts: [] };
  const studies = {
    digest: "synthetic-index", orders: report,
    ten: {
      trials: 1, actual_plays: 1, actual_attempts: 8, unique_puzzles: 1, unique_answer_sets: 1,
      arms: { A: "First", B: "Second" }, days_7_10: { A: result, B: result },
      by_date: { [day]: { A: result, B: result } },
      contrasts: { AB: { pairs: 1, closer: 0, worse: 0, tie: 1, mean_distance_delta: 0,
        by_date: { [day]: { pairs: 1, mean_distance_delta: 0 } } } },
    },
    variants: {
      example: { date: day, slot: "1A", persona: "sports_fan", source: "#", arms: { direct: example, indirect: example } },
      totals: { boards: { direct_all_in_band: 0, indirect_all_in_band: 0 }, all: {
        pairs: 3, direct_hit: 0, indirect_hit: 0, direct_solved: 3, indirect_solved: 3, direct_in_band: 0,
        indirect_in_band: 0, entered_band: 0, left_band: 0,
      } },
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
  await menu.getByRole("button", { name: report ? "Clues" : "Clue swap", exact: true }).click();
  await expect(page.getByRole("heading", { name: "What can one clue change?" })).toBeVisible();
}

test("order study compares both directions, expected scores and board-level joint rates", async ({ page, baseURL }) => {
  await openStudies(page, baseURL!, orders);
  await page.getByRole("button", { name: "Clue order", exact: true }).click();
  const panel = page.locator(".order-study");
  await expect(panel.getByRole("status")).toContainText("Learning came closer");
  await expect(panel.locator(":scope > table tbody td")).toHaveText([
    "0.50000", "0.00000", "-0.50000", "0.75000", "0.50000", "-0.25000",
  ]);
  const slider = panel.getByRole("slider");
  const values = panel.locator(".order-frequency-values b");
  const heights = (side: string) => panel.locator(`.order-frequency-bars i.${side}`).evaluateAll(items =>
    items.map(item => parseFloat((item as HTMLElement).style.height)));
  expect(await heights("fixed")).toEqual([0, 0, 0, 0, 75, 25, 0, 0, 0]);
  expect(await heights("learning")).toEqual([0, 0, 0, 0, 0, 0, 50, 50, 0]);
  await expect(values).toHaveText(["25.000%", "0.000%"]);
  await slider.press("ArrowRight");
  await expect(values).toHaveText(["0.000%", "50.000%"]);
  await expect(slider).toHaveAttribute("aria-valuetext", /Learning 60,000.0, 50.000%/);
  await panel.getByRole("button", { name: "Recorded" }).click();
  expect(await heights("learning")).toEqual([0, 0, 0, 0, 0, 0, 100, 0, 0]);
  await expect(values).toHaveText(["0.000%", "100.000%"]);
  await panel.getByText("Could all three reach 5–6 together?").click();
  const joint = panel.getByRole("row", { name: /Uniform expectation/ });
  await expect(joint.locator("td")).toHaveText(["6.250%", "12.500%"]);
  const filter = panel.getByRole("combobox");
  await filter.selectOption("sports_fan");
  await expect(panel.getByText("Could this reader reach 5–6?")).toBeVisible();
  await expect(joint.locator("td")).toHaveText(["25.000%", "50.000%"]);
  await filter.selectOption("2001-01-02");
  await expect(panel.getByRole("status")).toContainText("The fixed creator came closer");
  await expect(panel.locator(":scope > table tbody td").last()).toHaveText("+0.12500");
  await panel.getByRole("button", { name: "Uniform" }).click();
  await expect(values).toHaveText(["0.000%", "12.500%"]);
  await slider.press("Home");
  await expect(slider).toHaveValue("0");
  await slider.press("End");
  await expect(slider).toHaveValue("8");
  await panel.getByText("Crossings and stops", { exact: true }).click();
  await expect(panel.getByRole("row", { name: /Gap to maximum/ }).locator("td")).toHaveText(["0", "15,000"]);
  await page.getByText("Check this study", { exact: true }).click();
  await expect(page.getByText("python -B -m tools.order_study --check", { exact: true })).toBeVisible();
  const audit = await new AxeBuilder({ page }).include("dialog")
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(audit.violations.map(v => [v.id, v.nodes[0].target, v.nodes[0].failureSummary])).toEqual([]);
  await page.getByRole("button", { name: "Clue swap", exact: true }).click();
  await expect(panel).toHaveCount(0);
});

test("older study indexes keep the direct Clue swap menu entry", async ({ page, baseURL }) => {
  await openStudies(page, baseURL!);
  await expect(page.getByRole("group", { name: "Clue comparison" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Clue order" })).toHaveCount(0);
});
