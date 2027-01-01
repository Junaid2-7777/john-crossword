import AxeBuilder from "@axe-core/playwright";
import { expect, test as base, type APIRequestContext, type Locator, type Page } from "@playwright/test";
import type { Overview } from "../components/results";
import type { TransferLog } from "../components/transfer";
import { PEOPLE } from "../lib/model";

const path = "/api/results/transfer.json";
const comparisons = ["access", "overall", "fixed"] as const;
type Search = TransferLog["rows"][number];
type Setting = keyof Search["picks"];

const test = base.extend<{ calls: string[] }>({
  calls: async ({ context, baseURL }, run) => {
    const origin = new URL(baseURL!).origin;
    const calls: string[] = [], problems: string[] = [];
    context.on("weberror", event => problems.push(event.error().message));
    context.on("console", event => {
      if (/hydrat|server[- ]render|useLayoutEffect/i.test(event.text())) problems.push(event.text());
    });
    await context.route("**/*", route => {
      const req = route.request(), url = new URL(req.url());
      if (url.origin === origin && ["GET", "HEAD"].includes(req.method())) {
        if (url.pathname === path) calls.push(req.method());
        return route.continue();
      }
      problems.push("Blocked " + req.method() + " " + req.url());
      return route.abort();
    });
    await context.routeWebSocket(/.*/, socket => { problems.push(socket.url()); return socket.close(); });
    await run(calls);
    expect(problems).toEqual([]);
  },
});

async function open(page: Page, request: APIRequestContext, calls: string[]) {
  const response = await request.get("/api/results", { maxRedirects: 0 });
  expect(response.status()).toBe(200);
  const { transfer }: Overview = await response.json();
  test.skip(!transfer, "Requires the verified comparison on two extra dates");
  await page.goto("/");
  await page.getByRole("button", { name: "Study results", exact: true }).click();
  const section = page.getByRole("region", { name: "Two extra dates", exact: true });
  await section.getByText("Compare forecasts and scores", { exact: true }).click();
  const pane = section.locator(".joint-breakdown");
  const dates = section.getByRole("group", { name: "Extra dates" }).getByRole("button");
  const settings = section.getByRole("group", { name: "Compare the five groups with" }).getByRole("button");
  await dates.nth(1).click();
  await settings.last().click();
  const toggle = pane.locator("summary");
  await expect(toggle).toContainText("30 Dec");
  await expect(section.locator(".transfer-detail a[href^='#news/']")).toHaveCount(2);
  await expect(section.locator(".hash button")).toHaveCount(3);
  await expect(section.getByRole("link", { name: "Every comparison · JSON" })).toHaveAttribute("href", path);
  expect(calls).toEqual([]);
  return { transfer: transfer!, pane, dates, settings, section, toggle };
}

function scores(row: Search, setting: Setting) {
  return row.boards[row.picks[setting]].scores;
}
function count(row: Search, setting: Setting) {
  return scores(row, setting).filter(x => x === 5 || x === 6).length;
}
function readerCells(rows: Search[], order: TransferLog["readers"], comparison: Setting) {
  return PEOPLE.flatMap(who => (["groups", comparison] as const).flatMap(key => {
    const totals = [0, 0, 0];
    for (const row of rows) {
      const value = scores(row, key)[order.indexOf(who)];
      totals[value < 5 ? 0 : value > 6 ? 2 : 1]++;
    }
    return totals.map(String);
  }));
}

async function pick(chart: Locator, bucket: number, column: number) {
  const button = chart.locator("tbody tr").nth(bucket).getByRole("button").nth(column);
  await button.press("Enter");
  await expect(button).toHaveAttribute("aria-pressed", "true");
  await expect(button).toBeFocused();
}

test("reader distribution reuses one transfer request and filters both settings to identical searches", async ({ page, request, calls }) => {
  const { transfer, pane, dates, settings, section, toggle } = await open(page, request, calls);
  const reply = page.waitForResponse(r => new URL(r.url()).pathname === path);
  await toggle.press("Enter");
  const log: TransferLog = await (await reply).json();
  expect(log.digest).toBe(transfer.digest);
  expect(log.rows).toHaveLength(transfer.summary.overall.pairs);
  const chart = pane.getByRole("table", { name: "Readers in range per search" });
  const table = pane.getByRole("table", { name: "Reader scores on matching pairs" });
  const all = pane.getByRole("button", { name: "All pairs" });
  await expect(table).toBeVisible();
  for (const [i, day] of ["", ...Object.keys(transfer.summary.dates).sort()].entries()) {
    await dates.nth(i).click();
    const rows = log.rows.filter(row => !day || row.date === day);
    const scope = day ? transfer.summary.dates[day] : transfer.summary.overall;
    await expect(section.locator(".transfer-bars b")).toHaveText(
      (["groups", ...comparisons] as const).map(key => scope.arms[key].mean_distance.toFixed(4)));
    await expect(toggle).toContainText(scope.pairs + " pairs");
    for (const [j, compare] of comparisons.entries()) {
      await settings.nth(j).click();
      const arms = ["groups", compare] as const;
      const histogram = [0, 1, 2, 3].flatMap(k => arms.map(key => rows.filter(row => count(row, key) === k).length));
      expect(histogram.slice(6)).toEqual(arms.map(key => scope.arms[key].joint));
      await expect(chart.locator("button b")).toHaveText(histogram.map(String));
      const distinct = arms.map(key => new Set(rows.filter(row => count(row, key) === 3)
        .map(row => [row.date, row.picks[key]].join("."))).size);
      await expect(chart.locator("tfoot td")).toHaveText(distinct.map(String));
      if (day === "2026-12-31") expect([histogram[6], distinct[0]]).toEqual([17, 6]);
      await expect(table.locator("td")).toHaveText(readerCells(rows, log.readers, compare));

      for (const k of [0, 1, 2, 3]) {
        for (const [column, key] of arms.entries()) {
          await pick(chart, k, column);
          const subset = rows.filter(row => count(row, key) === k);
          if (subset.length) {
            await expect(pane.getByRole("status")).toContainText("Same " + subset.length + " search");
            await expect(table.locator("td")).toHaveText(readerCells(subset, log.readers, compare));
          } else {
            await expect(pane.getByRole("status")).toContainText("No searches");
            await expect(table).toHaveCount(0);
          }
          if (day === "2026-12-30" && k === 2 && key === "groups") {
            await expect(pane.getByRole("status")).toContainText("221 searches where Five groups put 2 readers in range");
            await expect(table.locator("tbody td:nth-of-type(-n+3)")).toHaveText(
              ["0", "218", "3", "114", "107", "0", "0", "117", "104"]);
          }
        }
      }
      // The main outcomes table must keep its full denominator, even while a subset is selected.
      const outcomes = section.locator(".transfer-detail > table").first();
      await expect(outcomes.locator("thead th").first()).toContainText("all " + scope.pairs + " pairs");
      await expect(outcomes.locator("tbody tr").first().locator("td")).toHaveText(arms.map(key => String(scope.arms[key].joint)));
      await all.press("Space");
      await expect(all).toHaveAttribute("aria-pressed", "true");
      await expect(table.locator("td")).toHaveText(readerCells(rows, log.readers, compare));
    }
  }
  // Keep the condition when its count falls to zero on the other date.
  await pick(chart, 3, 0);
  await dates.nth(1).click();
  await expect(pane.getByRole("status")).toContainText("No searches where Five groups put 3 readers in range");
  await all.click();
  await toggle.click();
  await toggle.click();
  await expect(table).toBeVisible();
  expect(calls).toEqual(["GET"]);
  const audit = await new AxeBuilder({ page }).include("dialog[open]")
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(audit.violations.map(v => [v.id, v.nodes[0].failureSummary])).toEqual([]);
});

test("a transfer read error and a mismatched file can be retried without losing the selected date", async ({ page, request, calls }) => {
  const { section, toggle, pane } = await open(page, request, calls);
  let attempts = 0;
  await page.route(path, async route => {
    expect(route.request().method()).toBe("GET");
    if (++attempts === 1) return route.fulfill({ status: 503, json: { error: "Temporary read failure" } });
    if (attempts === 2) return route.fulfill({ json: { digest: "unrelated" } });
    return route.fallback();
  });
  await toggle.click();
  const problem = pane.getByRole("alert");
  await expect(problem).toContainText("Temporary read failure");
  await expect(section.locator(".transfer-bars b")).toHaveCount(4);
  const retry = pane.getByRole("button", { name: "Retry" });
  await retry.press("Enter");
  await expect(problem).toContainText("do not match");
  await retry.press("Enter");
  await expect(problem).toHaveCount(0);
  await expect(pane.getByRole("status")).toHaveText("All 256 paired searches");
  await expect(toggle).toContainText("30 Dec");
  await expect(pane.locator(".joint-counts thead th").last()).toHaveText("Fixed");
  expect(calls).toEqual(["GET"]);
  expect(attempts).toBe(3);
});
