import AxeBuilder from "@axe-core/playwright";
import { expect, test as base, type APIRequestContext, type Locator, type Page } from "@playwright/test";
import type { Overview } from "../components/results";
import type { WordingEntry, WordingReport } from "../components/wording";

const marksPath = "/api/results/wording.json";
async function read<T>(request: APIRequestContext, path: string): Promise<T> {
  const response = await request.get(path, { maxRedirects: 0 });
  expect(response.status(), path).toBe(200);
  return response.json();
}

const test = base.extend<{ calls: string[] }>({
  calls: async ({ baseURL, context }, run) => {
    const origin = new URL(baseURL!).origin;
    const errors: string[] = [], calls: string[] = [];
    context.on("weberror", event => errors.push(event.error().message));
    context.on("console", event => {
      if (/hydrat|server[- ]render|useLayoutEffect/i.test(event.text())) errors.push(event.text());
    });
    await context.route("**/*", route => {
      const req = route.request(), url = new URL(req.url());
      if (url.origin === origin && ["GET", "HEAD"].includes(req.method())) {
        if (url.pathname === marksPath || url.pathname.startsWith("/api/news/")) calls.push(url.pathname);
        return route.continue();
      }
      errors.push(`Blocked ${req.method()} ${req.url()}`);
      return route.abort();
    });
    await context.routeWebSocket(/.*/, socket => { errors.push(socket.url()); return socket.close(); });
    await run(calls);
    expect(errors).toEqual([]);
  },
});

async function open(page: Page, request: APIRequestContext) {
  const data = await read<Overview>(request, "/api/results");
  test.skip(!data.wording, "Requires the verified wording sheets");
  expect(data.wording).toBe(true);
  await page.goto("/");
  const response = page.waitForResponse(r => new URL(r.url()).pathname === marksPath);
  await page.getByRole("button", { name: "Study results", exact: true }).click();
  const panel = page.getByRole("dialog", { name: "Study results" });
  const trigger = panel.getByRole("button", { name: "Wording", exact: true });
  // Results preloads the separate marks file before its tab is selected.
  const report: WordingReport = await (await response).json();
  await trigger.click();
  const body = panel.locator(".wording");
  const slider = body.getByRole("slider", { name: "Wording entry" });
  const filter = body.getByRole("combobox", { name: "Filter wording examples" });
  const reveal = body.getByRole("button", { name: "Reveal answer and notes" });
  await expect(reveal).toBeVisible();
  return { body, report, slider, filter, reveal };
}

async function masked(body: Locator, clues: WordingEntry[]) {
  await expect(body.locator(".wording-text p")).toHaveText(clues.map(e => e.clue));
  await expect(body.locator(".wording-letters b")).toHaveText(Array(clues[0].letters).fill(""));
  await expect(body.locator(".wording-notes, .review-evidence, .wording-paper .topic")).toHaveCount(0);
}
async function revealed(body: Locator, clues: WordingEntry[]) {
  await expect(body.locator(".wording-letters b")).toHaveText([...clues[0].answer]);
  await expect(body.locator(".review-mark span b")).toHaveText(clues.flatMap(e => [e.A.flag, e.B.flag]));
  await expect(body.locator(".wording-notes p")).toHaveText(clues.flatMap(e => [e.A.note, e.B.note]));
  await expect(body.locator(".wording-notes").last()).toBeInViewport();
}

test("the nine dated practice edits stay masked until reveal, including both directions of change", async ({ page, request, calls }) => {
  const { body, report, slider, filter, reveal } = await open(page, request);
  const edits = body.getByRole("button", { name: /^Practice edits/ });
  if (report.finals?.length) await edits.click();
  await expect(edits).toHaveAttribute("aria-pressed", "true");
  await expect(body.locator(".wording-comparison .budget-row b")).toHaveText(["58 / 80", "61 / 80"]);
  const pairs = report.revision.flatMap(after => {
    const before = report.original.find(e => e.date === after.date && e.answer === after.answer);
    return before && before.clue !== after.clue ? [[before, after]] : [];
  });
  expect(pairs).toHaveLength(9);
  await expect(slider).toHaveAttribute("max", "9");
  for (const [i, pair] of pairs.entries()) {
    await slider.press(i ? "ArrowRight" : "Home");
    await masked(body, pair);
    await reveal.press("Enter");
    await revealed(body, pair);
    const passages = [...new Set(pair.map(e => e.excerpt))];
    await expect(body.locator(".review-evidence blockquote")).toHaveText(passages);
  }
  await filter.selectOption("cleared");
  await expect(slider).toHaveAttribute("max", "5");
  await filter.selectOption("raised");
  await expect(slider).toHaveAttribute("max", "1");
  await expect(slider).toBeDisabled();
  const gained = pairs.find(([a, b]) => a.A.flag === "-" && a.B.flag === "-" && (b.A.flag !== "-" || b.B.flag !== "-"))!;
  await masked(body, gained);
  await reveal.click();
  await revealed(body, gained);
  expect(calls).toEqual([marksPath]);
  for (const [i, entry] of gained.entries()) {
    const source = body.locator(".review-evidence section").nth(i);
    await expect(source.getByRole("link", { name: "AllIndia.news" })).toHaveAttribute("href", entry.url);
    const button = source.getByRole("button", { name: /^Open in News/ });
    await button.press("Enter");
    const article = page.getByRole("dialog", { name: /^Article/ });
    const passage = article.locator("[data-source-range]");
    await expect(passage).toHaveText(entry.excerpt);
    await expect(passage).toBeInViewport();
    expect(calls.at(-1)).toBe(`/api/news/${entry.date}/${entry.article}`);
    await page.keyboard.press("Escape");
    await expect(button).toBeFocused();
  }
});

test("first reads count shared prompts once and distinguish one flag from different flag types", async ({ page, request, calls }) => {
  const { body, report, slider, filter, reveal } = await open(page, request);
  await body.getByRole("button", { name: /^Practice first reads/ }).click();
  const rows = Array.from(new Map([...report.original, ...report.revision].map(r => [r.item, r])).values())
    .sort((a, b) => a.item - b.item);
  await expect(body.locator(".first-read-summary b")).toHaveText(["99", "6", "33"]);
  await expect(slider).toHaveAttribute("max", "138");
  await slider.press("End");
  await masked(body, [rows.at(-1)!]);
  await filter.selectOption("different");
  const disagreements = rows.filter(e => e.A.flag !== e.B.flag);
  expect(disagreements).toHaveLength(9);
  for (const [i, entry] of disagreements.entries()) {
    if (i) await body.getByRole("button", { name: "Next clue" }).click();
    await masked(body, [entry]);
    await reveal.click();
    await revealed(body, [entry]);
    await expect(body.locator(".review-dispute")).toHaveText(entry.A.flag === "-" || entry.B.flag === "-" ?
      "Only one review raised a flag." : "The flag types differ.");
  }
  await body.getByRole("button", { name: "Hide answer and notes" }).click();
  await masked(body, [disagreements.at(-1)!]);
  await filter.selectOption("one");
  await expect(slider).toHaveAttribute("max", "6");
  await body.getByText("First-read counts and method", { exact: true }).click();
  await expect(body.getByRole("table", { name: "Flags on distinct clues" }).locator("td")).toHaveText(
    ["11", "30", "4", "37", "101", "13", "27", "5", "35", "103"]);
  await expect(body.getByRole("table", { name: /Unflagged practice/ }).locator("td")).toHaveText(
    ["20 / 22", "20 / 22", "4 / 9", "8 / 9", "34 / 49", "33 / 49"]);
  const exportLink = body.getByRole("link", { name: "Marks JSON" });
  await expect(exportLink).toHaveAttribute("href", marksPath);
  await expect(exportLink).toHaveAttribute("download");
  const axe = await new AxeBuilder({ page }).include("dialog[open]")
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(axe.violations.map(v => [v.id, v.nodes[0].failureSummary])).toEqual([]);
  for (const [name, count] of [[/^Practice edits/, "9"], [/^Practice first reads/, "138"], [/^Practice edits/, "9"]] as const) {
    await body.getByRole("button", { name }).click();
    await expect(slider).toHaveCount(1);
    await expect(slider).toHaveAttribute("max", count);
    await expect(body.locator(".wording-prompt")).toHaveCount(1);
    await expect(reveal).toBeVisible();
  }
  expect(calls).toEqual([marksPath]);
});

test("an installation without the wording sheets hides the tab and skips the file", async ({ page, request, calls }) => {
  const data = await read<Overview>(request, "/api/results");
  delete data.wording;
  await page.route("/api/results", route => route.fulfill({ json: data }));
  await page.goto("/");
  await page.getByRole("button", { name: "Study results", exact: true }).click();
  const panel = page.getByRole("dialog", { name: "Study results" });
  await expect(panel.locator(".study")).toBeVisible();
  await expect(panel.getByRole("button", { name: "Wording", exact: true })).toHaveCount(0);
  expect(calls).toEqual([]);
});
