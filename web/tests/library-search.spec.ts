import AxeBuilder from "@axe-core/playwright";
import { expect, test as base, type APIRequestContext, type Page } from "@playwright/test";
import type { LibraryPage } from "../components/library-search";
import type { Boot, Library, RunDetail, Span, Story } from "../lib/model";

const n = (count: number) => count.toLocaleString("en-US");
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
    context.on("console", event => {
      if (event.type() === "error" || /hydrat|server[- ]render|useLayoutEffect/i.test(event.text())) issues.push(event.text());
    });
    context.on("response", response => {
      if (response.status() >= 400) issues.push(`${response.status()} ${response.url()}`);
    });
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

async function library(page: Page, request: APIRequestContext) {
  const boot = await read<Boot>(request, "/api/bootstrap");
  const run = boot.runs.find(r => r.source === "reference" && r.kind === "suite" && r.config.budget === "10");
  test.skip(!run, "Requires an included 10-per-topic benchmark");
  const mark = run!.id + "/1";
  const day = run!.config.days[0];
  await page.goto(`/#news/${mark}/${day}/control`);
  const scope = page.getByRole("button", { name: /^Only articles from the selected run/ });
  await expect(scope).toHaveAttribute("aria-pressed", "true");
  const all = page.getByRole("button", { name: "All dates", exact: true });
  const one = page.getByRole("button", { name: "This date", exact: true });
  await expect(one).toHaveAttribute("aria-pressed", "true");
  await all.click();
  await expect(scope).toHaveAttribute("aria-pressed", "false");
  return { scope, all, one, mark, id: run!.id, boot };
}

async function checkDates(page: Page, result: LibraryPage) {
  const dates = Object.keys(result.dates).sort().reverse();
  const chart = page.getByRole("group", { name: "Browse matches by date" });
  await expect(chart.getByRole("button")).toHaveCount(dates.length);
  expect(await chart.locator("time").evaluateAll(nodes => nodes.map(node => node.getAttribute("datetime")))).toEqual(dates);
  const peak = Math.max(1, ...Object.values(result.dates));
  const bars = await chart.locator("i").evaluateAll(nodes => nodes.map(node => parseFloat(node.style.width)));
  expect(bars).toHaveLength(dates.length);
  for (const [i, date] of dates.entries()) {
    const count = result.dates[date];
    expect(bars[i]).toBeCloseTo(count * 100 / peak, 3);
    await expect(chart.getByRole("button").nth(i)).toContainText(n(count) + " match");
  }
}

async function passage(page: Page, request: APIRequestContext, day: string, id: string, span: Span) {
  const { article } = await read<Story>(request, `/api/news/${day}/${id}`);
  const dialog = page.getByRole("dialog", { name: /^Article/ });
  const range = dialog.locator("[data-source-range]");
  await expect(dialog.getByRole("heading", { name: article.title })).toBeVisible();
  await expect(range).toHaveText(Array.from(article[span.field]).slice(span.start, span.end).join(""));
  await expect(range).toBeInViewport();
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
}

test("article search groups the full library, then restricts dates and evidence to the selected run", async ({ page, request }) => {
  const { scope, one, mark, id, boot } = await library(page, request);
  const download = page.getByRole("link", { name: "Download library metadata (JSON)" });
  await expect(download).toHaveAttribute("download");
  await expect(download).toHaveAttribute("href", "/api/news/datasets.json");
  const catalog = await read<Library>(request, "/api/news/datasets.json");
  expect(catalog.editions.map(e => e.date)).toEqual(boot.library.editions.map(e => e.date));
  const results = page.locator(".library-results");
  await expect(results.locator("h3")).toHaveText(n(catalog.totals.articles) + " articles");
  await page.getByRole("button", { name: "Next page" }).click();
  await expect(results.locator(".pager")).toContainText("16–30");
  await expect(results).toBeFocused();
  const query = page.getByRole("searchbox", { name: "Search articles" });
  await query.fill("india");
  await expect(results.locator(".story-snippet mark").first()).toHaveText(/india/i);
  await expect(results.locator(".pager")).toContainText("1–15");
  await scope.click();
  await page.getByRole("button", { name: /^Sports/ }).first().click();
  const data = await read<LibraryPage>(request, `/api/news/search?mode=reports&q=india&topic=sports&run=${id}&limit=15`);
  const run = await read<RunDetail>(request, "/api/runs/" + id);
  expect(Object.keys(data.dates).sort()).toEqual(Object.keys(run.manifests!).sort());
  await expect(query).toHaveValue("india");
  await expect(results.locator("h3")).toHaveText(n(data.total) + " articles");
  await expect(page.locator(".filters button").filter({ hasText: "Current affairs" })).toContainText(n(data.counts.current_affairs));
  await checkDates(page, data);
  const item = data.items.find(row => "snippet" in row && row.match?.field === "body");
  if (!item || !("snippet" in item) || !item.match) throw new Error("Expected a saved body match");
  const row = results.locator(".story").filter({ hasText: item.title }).first();
  await expect(row.locator(".story-snippet")).toHaveText(item.snippet!);
  await row.click();
  await passage(page, request, item.date, item.id, item.match);
  await expect(row).toBeFocused();
  const violations = await new AxeBuilder({ page }).include(".page-news")
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(violations.violations.map(v => [v.id, v.nodes[0].failureSummary])).toEqual([]);
  const date = data.items[0].date;
  await results.locator(".result-date").first().press("Enter");
  await expect(page).toHaveURL(url => url.hash === `#news/${mark}/${date}/control`);
  await expect(one).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(".library-detail h2")).toBeFocused();
  await expect(scope).toHaveAttribute("aria-pressed", "true");
  await expect(query).toHaveValue("india");
  await expect(page.locator(".library-detail .story")).toHaveCount(data.dates[date]);
  await expect(page.getByRole("link", { name: "Replay", exact: true })).toHaveAttribute("href", `#replay/${mark}/control`);
});

test("clue search retains variants, zero dates, literal punctuation and keyboard edition selection", async ({ page, request }) => {
  const { scope, one, mark, id, boot } = await library(page, request);
  await page.getByRole("button", { name: "Clues", exact: true }).click();
  const results = page.locator(".library-results");
  await expect(results.locator("h3")).toHaveText(n(boot.library.answers) + " possible answers");
  const query = page.getByRole("searchbox", { name: "Search clues" });
  await query.fill("india");
  await scope.click();
  await page.getByRole("button", { name: /^Sports/ }).first().click();
  const data = await read<LibraryPage>(request, `/api/news/search?mode=words&q=india&topic=sports&run=${id}&limit=15`);
  await expect(results.locator("h3")).toHaveText(n(data.total) + " possible answers");
  await checkDates(page, data);
  const item = data.items.find(row => "answer" in row && row.variants.length > 1 && row.variants.some(v => /india/i.test(v.clue)));
  if (!item || !("answer" in item)) throw new Error("Expected multiple saved clue variants");
  const row = results.locator(".variant").nth(data.items.indexOf(item));
  await expect(row.locator("b")).toHaveText(item.answer);
  await expect(row.locator(".variant-item")).toHaveCount(item.variants.length);
  const variant = item.variants.find(v => /india/i.test(v.clue))!;
  await row.getByRole("button").filter({ hasText: variant.clue }).click();
  await passage(page, request, item.date, item.article_id, variant.evidence);
  await query.fill(item.answer);
  await expect(results.locator(".variant b mark").first()).toHaveText(item.answer);
  await query.fill("no match [.*");
  await expect(results.getByText("No possible answers match this search.")).toBeVisible();
  await expect(page.locator(".match-dates b")).toHaveText(Object.keys(data.dates).map(() => "0 matches"));
  await results.getByRole("button", { name: "Clear filters" }).click();
  await expect(query).toHaveValue("");
  await expect(scope).toHaveAttribute("aria-pressed", "true");
  const date = item.date;
  const rowButton = page.locator(".match-dates button").filter({ has: page.locator(`time[datetime="${date}"]`) });
  await rowButton.press("Enter");
  await expect(page).toHaveURL(url => url.hash === `#news/${mark}/${date}/control`);
  await expect(one).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(".library-detail h2")).toBeFocused();
  await expect(page.getByRole("slider", { name: "Browse news editions" })).toBeVisible();
  await expect(page.locator(".library-detail .variant").first()).toBeVisible();
});

test("shared article drawers restore focus and scroll locks through stacked and replacement dialogs", async ({ page, request }) => {
  const boot = await read<Boot>(request, "/api/bootstrap");
  test.skip(!boot.default_run || !boot.position, "Requires an included replay");
  await page.goto("/");
  await page.getByRole("button", { name: /^Attempt 1 ·/ }).click();
  const dialogs = page.locator("dialog[open]");
  const lock = () => page.evaluate(() => document.body.style.overflow);
  const before = await lock();
  const inspect = page.getByRole("button", { name: "Inspect guess" });
  await inspect.press("Enter");
  const record = page.getByRole("dialog", { name: /Decision record/ });
  const readArticle = record.getByRole("button", { name: "Read article" });
  await readArticle.press("Enter");
  await expect(dialogs).toHaveCount(2);
  await expect(page.getByRole("dialog", { name: /^Article/ }).locator("[data-source-range]")).toBeInViewport();
  await page.keyboard.press("Escape");
  await expect(dialogs).toHaveCount(1);
  await expect(readArticle).toBeFocused();
  expect(await lock()).toBe("hidden");
  await record.getByRole("button", { name: "Close", exact: true }).press("Enter");
  await expect(inspect).toBeFocused();
  await expect(dialogs).toHaveCount(0);
  expect(await lock()).toBe(before);

  const help = page.getByRole("button", { name: "How it works" });
  await help.press("Enter");
  await dialogs.getByRole("button", { name: "Engine details" }).press("Enter");
  await expect(dialogs).toHaveCount(1);
  await expect(dialogs.getByRole("heading", { name: "Local session" })).toBeVisible();
  expect(await lock()).toBe("hidden");
  await page.keyboard.press("Escape");
  await expect(help).toBeFocused();
  expect(await lock()).toBe(before);
});
