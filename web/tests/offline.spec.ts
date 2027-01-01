import AxeBuilder from "@axe-core/playwright";
import { expect, test as base, type APIRequestContext, type Page } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { CELLS, PEOPLE, type Boot, type Game, type Replay, type Run, type Story } from "../lib/model";

type Saved = { run: Run; position: number; mark: string; trace: Replay };

async function get<T>(request: APIRequestContext, path: string): Promise<T> {
  const response = await request.get(path, { maxRedirects: 0 });
  expect(response.status(), path).toBe(200);
  return response.json();
}

const test = base.extend<{ offlineGuard: void; saved: Saved }>({
  offlineGuard: [async ({ context, baseURL }, runTest) => {
    const origin = new URL(baseURL!).origin;
    const problems: string[] = [];
    context.on("weberror", error => problems.push(error.error().message));
    context.on("request", request => {
      if (new URL(request.url()).origin !== origin) problems.push(`External request ${request.url()}`);
    });
    context.on("response", response => {
      if (response.status() >= 400) problems.push(`${response.status()} ${response.url()}`);
    });
    // Guard every frame and popup. External publisher links must stay dormant.
    await context.route("**/*", async route => {
      const url = new URL(route.request().url());
      const method = route.request().method();
      const check = method === "POST" && /^\/api\/play\/[a-z0-9-]+\/\d+\/check$/.test(url.pathname);
      if (url.origin === origin && (check || method === "GET" || method === "HEAD")) return route.continue();
      problems.push(`Blocked ${method} ${url}`);
      await route.abort("blockedbyclient");
    });
    await context.routeWebSocket(/.*/, async socket => {
      problems.push(`Unexpected socket ${socket.url()}`);
      await socket.close();
    });
    await runTest();
    expect(problems).toEqual([]);
  }, { auto: true }],
  // This API client has its own storage and network context, separate from the human player.
  saved: async ({ request }, provide) => {
    const boot = await get<Boot>(request, "/api/bootstrap");
    const run = boot.runs.find(item => item.id === boot.default_run);
    if (!run || !boot.position) throw new Error("No saved default puzzle in the test home");
    const position = boot.position;
    const trace = await get<Replay>(request, `/api/runs/${run.id}/rounds/${position}`);
    await provide({ run, position, mark: `${run.id}/${position}`, trace });
  },
});

const nav = (page: Page, name: string) =>
  page.getByRole("navigation", { name: "Main" }).getByRole("link", { name, exact: true });
const readerNames = { sports_fan: "Sports", entertainment_fan: "Entertainment", current_affairs_fan: "Current affairs" };

test("replay follows each reader and steps through the saved attempts", async ({ page, saved }) => {
  await page.goto("/");
  const readers = page.getByRole("group", { name: "Choose a reader to replay" });
  const attempt = page.getByRole("region", { name: "Current attempt" });
  for (const who of PEOPLE) {
    const label = readerNames[who];
    const correct = saved.trace.metrics.solved[who];
    const pick = readers.getByRole("button", {
      name: new RegExp(`^${label} ${correct} / 8( In range)?$`),
    });
    await pick.click();
    await expect(pick).toHaveAttribute("aria-pressed", "true");
    await expect(page.getByRole("heading", { name: `${label} attempts` })).toBeVisible();
  }
  const moves = saved.trace.audits.current_affairs_fan.attempts;
  await page.getByRole("button", { name: "Restart replay" }).click();
  await expect(attempt).toContainText("Before the first attempt");
  await page.getByLabel("Playback speed").selectOption("0.5");
  await page.getByRole("button", { name: "Play replay" }).click();
  await page.getByRole("button", { name: "Pause replay" }).click();
  await expect(attempt).toContainText(`Attempt 1 of ${moves.length}`);
  await page.getByRole("button", { name: "Next attempt" }).click();
  await expect(attempt).toContainText(moves[1].reason);
  await expect(attempt).toContainText(`Attempt 2 of ${moves.length}`);
  await page.getByRole("button", { name: "Previous attempt" }).click();
  await expect(attempt).toContainText(moves[0].reason);
  if (saved.trace.control) {
    const versions = page.getByRole("group", { name: "Creator version" });
    await versions.getByRole("button", { name: "Control" }).click();
    await expect(page.getByRole("heading", { name: "Fixed control" })).toBeVisible();
    await versions.getByRole("button", { name: "Learning" }).click();
    await expect(page.getByRole("heading", { name: "Creator update" })).toBeVisible();
  }
});

test("inspect a real decision and follow the exact source passage", async ({ page, request, saved }) => {
  const { trace } = saved;
  const move = trace.audits.sports_fan.attempts[0];
  const word = trace.choice.words.find(item => item.id === move.word)!;
  const option = trace.evidence[word.id].variants[word.variant_index];
  const story = await get<Story>(request, `/api/news/${trace.date}/${word.article_id}`);
  const { field, start, end } = option.evidence;
  const excerpt = Array.from(story.article[field]).slice(start, end).join("");
  expect(excerpt).toBe(option.excerpt);
  await page.goto("/");
  await page.getByRole("button", { name: /^Attempt 1 ·/ }).click();
  await page.getByRole("button", { name: "Inspect guess" }).click();
  const record = page.getByRole("dialog", { name: /Decision record/ });
  await expect(record).toContainText(word.clue);
  await expect(record).toContainText(move.reason);
  if (move.evidence) await expect(record).toContainText(move.evidence);
  await expect(record).toContainText(excerpt);
  const controls = record.getByRole("group", { name: "Compare readers on this clue" });
  for (const who of PEOPLE) {
    const select = controls.getByRole("button", { name: new RegExp("^" + readerNames[who] + ",") });
    const attempt = trace.audits[who].attempts.find(a => a.word === word.id);
    await select.click();
    await expect(select).toHaveAttribute("aria-pressed", "true");
    await expect(select).toContainText(attempt ? attempt.guess || "Blank" : "Skipped");
    await expect(record).toContainText(attempt ? attempt.reason : "The reader stopped");
    const candidates = !attempt ? [] : [...(attempt.guess ? [attempt.guess] : []), ...attempt.alternatives.map(a => a.word)];
    await expect(record.locator(".ranks strong")).toHaveText(candidates);
    await expect(record).toContainText(word.clue);
  }
  await expect(record.getByRole("link", { name: "Original" })).toHaveAttribute("href", story.article.url);
  await record.getByRole("button", { name: "Read article" }).click();
  const article = page.getByRole("dialog", { name: /^Article/ });
  await expect(article.getByRole("heading", { name: story.article.title })).toBeVisible();
  await article.getByRole("button", { name: /^Find / }).click();
  const highlight = article.locator("[data-source-range]");
  await expect(highlight).toBeInViewport();
  expect(await highlight.textContent()).toBe(excerpt);
  await page.keyboard.press("Escape");
  await expect(record).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(record).toHaveCount(0);
});

test("masked play saves keyboard input, reloads, and checks a full solution locally", async ({ page, saved }) => {
  const path = `/api/play/${saved.mark}`;
  const leaks: string[] = [];
  page.on("request", req => {
    if (/^\/api\/runs\/.+\/(rounds|report)/.test(new URL(req.url()).pathname)) leaks.push(req.url());
  });
  const masked = page.waitForResponse(response => new URL(response.url()).pathname === path);
  await page.goto(`/#play/${saved.mark}`);
  const game: Game = await (await masked).json();
  expect(Object.keys(game).sort()).toEqual(["date", "mask", "slots"]);
  expect(game.mask.join("")).toMatch(/^[.#]+$/);
  expect(game.slots.map(slot => slot.id).sort()).toEqual(saved.trace.puzzle.words.map(w => w.id).sort());
  for (const slot of game.slots) {
    expect(Object.keys(slot).sort()).toEqual(["clue", "col", "direction", "id", "length", "row"]);
  }
  const first = game.slots[0];
  const start = page.getByRole("button", { name: new RegExp(`Row ${first.row}, column ${first.col}\\b`, "i") });
  await expect(start).toHaveAccessibleName(/^(?:\d+ )?Empty, row /i);
  await page.getByRole("button").filter({ hasText: first.clue }).click();
  await page.keyboard.press("z");
  await expect(start).toHaveAccessibleName(/^(?:\d+ )?Z, row /i);
  await page.keyboard.press("Backspace");
  await expect(start).toHaveAccessibleName(/^(?:\d+ )?Empty, row /i);
  await page.keyboard.press("Control+z");
  await expect(start).toHaveAccessibleName(/^(?:\d+ )?Z, row /i);
  await page.reload();
  await expect(start).toHaveAccessibleName(/^(?:\d+ )?Z, row /i);
  const answers = Object.fromEntries(saved.trace.puzzle.words.map(w => [w.id, w.answer]));
  for (const slot of game.slots) {
    await page.getByRole("button").filter({ hasText: slot.clue }).click();
    await page.keyboard.insertText(answers[slot.id]);
  }
  const checked = page.waitForResponse(response => new URL(response.url()).pathname === path + "/check");
  await page.getByRole("button", { name: `Check ${game.slots.length}` }).click();
  const result = await checked;
  expect(result.request().postDataJSON()).toEqual({ entries: answers });
  expect((await result.json()).complete).toBe(true);
  await expect(page.getByRole("status")).toContainText("entries correct");
  await expect(page.getByRole("button", { name: "Print a blank puzzle" })).toBeVisible();
  const sheet = page.locator(".paper-copy");
  await expect(sheet).not.toBeVisible();
  await page.emulateMedia({ media: "print" });
  await expect(sheet).toBeVisible();
  await expect(page.locator(".board")).not.toBeVisible();
  await expect(sheet.locator(".paper-line")).toHaveCount(8);
  await expect(sheet.locator(".paper-grid g")).toHaveCount(game.mask.join("").replaceAll("#", "").length);
  for (const label of await sheet.locator(".paper-grid text").allTextContents()) expect(label).toMatch(/^[1-8]$/);
  for (const slot of game.slots) await expect(sheet).toContainText(slot.clue);
  expect(leaks).toEqual([]);
});

test("news search finds the saved article and its clue", async ({ page, saved }) => {
  const { mark, trace } = saved;
  const word = trace.puzzle.words[0];
  await page.goto(`/#news/${mark}/${trace.date}`);
  const search = page.getByRole("searchbox", { name: "Search articles" });
  await search.fill("no-match-4d0c4a98");
  await expect(page.getByText("No articles match this search.")).toBeVisible();
  await search.fill(Array.from(word.source.title).slice(0, 55).join(""));
  await page.getByRole("button").filter({ hasText: word.source.title }).first().click();
  const article = page.getByRole("dialog", { name: /^Article/ });
  await expect(article.getByRole("heading", { name: word.source.title })).toBeVisible();
  await article.getByRole("button", { name: "Close" }).click();
  await page.getByRole("button", { name: "Clues", exact: true }).click();
  await page.getByRole("searchbox", { name: "Search clues" }).fill(Array.from(word.clue).slice(0, 55).join(""));
  await page.getByRole("button").filter({ hasText: word.clue }).first().click();
  await expect(article.locator("[data-source-range]")).toHaveText(
    trace.evidence[word.id].variants.find(v => v.clue === word.clue)!.excerpt!,
  );
});

test("source highlights keep code-point offsets after an emoji", async ({ page, saved }) => {
  const { trace } = saved;
  const word = trace.choice.words[0];
  const original = trace.evidence[word.id].variants[word.variant_index];
  // Some editions have only ASCII passages. Add a prefix in this browser response alone
  // so the actual excerpt stays intact and UTF-16 slicing would select the wrong text.
  await page.route(`/api/news/${trace.date}/${word.article_id}`, async route => {
    const response = await route.fetch({ maxRedirects: 0 });
    const story: Story = await response.json();
    const field = original.evidence.field;
    const prefix = "🧩 भारत · ";
    story.article[field] = prefix + story.article[field];
    for (const candidate of story.candidates) {
      for (const { evidence } of candidate.variants) {
        if (evidence.field === field) {
          evidence.start += Array.from(prefix).length;
          evidence.end += Array.from(prefix).length;
        }
      }
    }
    await route.fulfill({ response, json: story });
  });
  await page.goto("/");
  const longId = word.id.slice(0, -1) + (word.direction === "across" ? " Across" : " Down");
  await page.getByRole("button", { name: `Inspect ${longId}`, exact: true }).click();
  await page.getByRole("button", { name: "Read article" }).click();
  const article = page.getByRole("dialog", { name: /^Article/ });
  await expect(article).toContainText("🧩 भारत");
  await article.getByRole("button").filter({ hasText: word.clue }).first().click();
  await expect.poll(() => article.locator("[data-source-range]").textContent()).toBe(original.excerpt);
});

test("learning shows the recorded counts and per-reader forecast", async ({ page, saved }) => {
  const { trace } = saved;
  await page.goto("/");
  await nav(page, "Learning").click();
  await expect(page.getByRole("heading", { name: "Prediction and play" })).toBeVisible();
  if (trace.update) {
    await expect(page.getByText(trace.update.explanation, { exact: true })).toBeVisible();
    await page.getByRole("group", { name: "Chart metric" }).getByRole("button", { name: "Scores" }).click();
    await expect(page.getByRole("img", { name: /Sports by round/ })).toBeVisible();
  }
  await page.getByText("How the rates work", { exact: true }).click();
  const counts = page.getByRole("table").filter({ hasText: "Including prior" });
  await expect(counts.getByRole("cell")).toHaveText(CELLS.flatMap(key => trace.state_after.counts[key].map(String)));
  for (const who of PEOPLE) {
    await page.getByRole("button", { name: readerNames[who], exact: true }).click();
    const forecast = trace.choice.forecast[who];
    await expect(page.getByText("Expected solves").locator("..").getByRole("definition"))
      .toHaveText(forecast.expected_solved.toFixed(2));
    await expect(page.getByText("Actual solves").locator("..").getByRole("definition"))
      .toHaveText(String(trace.metrics.solved[who]));
  }
});

test("run history filters the saved run, downloads its rows and returns to replay", async ({ page, saved }) => {
  const { run, position, trace } = saved;
  await page.goto("/");
  await nav(page, "Runs").click();
  await page.getByRole("combobox", { name: "Filter runs" }).selectOption(run.source);
  const play = page.getByRole("link", { name: `Play puzzle ${position}`, exact: true });
  await expect(play).toHaveAttribute("href", `#play/${saved.mark}`);
  await page.getByText("Export results", { exact: true }).click();
  const csv = page.getByRole("link", { name: /All completed rows/ });
  await expect(csv).toHaveAttribute("href", `/api/runs/${run.id}/rounds.csv`);
  const downloading = page.waitForEvent("download");
  await csv.click();
  const download = await downloading;
  expect(await download.failure()).toBeNull();
  const rows = (await readFile(await download.path(), "utf8")).trimEnd().split(/\r?\n/);
  expect(rows[0]).toContain("record_sha256");
  expect(rows[position].split(",").at(-1)).toBe(trace.header.digest);
  await page.getByRole("link", { name: "Replay puzzle", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Puzzle replay" })).toBeVisible();
});

for (const [view, width, height] of [
  ["replay", 1366, 900], ["replay", 375, 812], ["play", 1366, 900], ["play", 375, 812],
] as const) {
  test(`${view} fits ${width}px and passes automated accessibility checks`, async ({ page, saved }) => {
    await page.setViewportSize({ width, height });
    await page.goto(`/#${view}/${saved.mark}`);
    const board = page.getByRole("group", { name: view === "play" ? /^Crossword grid/ : /^Sports fan/ });
    await expect(board).toBeVisible();
    await page.evaluate(() => document.fonts.ready);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    const rect = await board.boundingBox();
    expect(rect!.x).toBeGreaterThanOrEqual(0);
    expect(rect!.x + rect!.width).toBeLessThanOrEqual(width);
    const assessment = await new AxeBuilder({ page }).withTags([
      "wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa",
    ]).analyze();
    expect(assessment.violations.map(({ id, nodes }) => ({
      id, count: nodes.length, first: nodes[0].target, reason: nodes[0].failureSummary,
    }))).toEqual([]);
  });
}
