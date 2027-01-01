import AxeBuilder from "@axe-core/playwright";
import type { Overview } from "../components/results";
import type { Decision } from "../components/decision";
import type { ChallengeResult } from "../components/challenge";
import type { Placement } from "../components/placement";
import { path as slotPath } from "../components/board";
import type { Reading } from "../components/reading";
import { expect, test as base, type APIRequestContext, type Page } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { CELLS, PEOPLE, TOPICS, type Boot, type Game, type Replay, type Run, type RunDetail, type Story } from "../lib/model";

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
      const check = method === "POST" && (/^\/api\/play\/[a-z0-9-]+\/\d+\/(control\/)?(check|challenge)$/.test(url.pathname)
        || url.pathname === "/api/verification");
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

test("checkpoint plots trace one run and one study to their exact saved entries", async ({ page, request }) => {
  test.setTimeout(90_000);
  type Entry = { id: string; family: string; name: string; mode: string; first: number; latest: number;
    checkpoints: number; origin?: string; journal_id?: string };
  type Sample = { sequence: number; through?: number; plays?: number; attempts?: number };
  const { items } = await get<{ items: Entry[] }>(request, "/api/benchmarks");
  const run = items.find(e => e.origin === "registered" && e.journal_id === "practice-full-10000")!;
  expect(run.checkpoints).toBeGreaterThan(100);
  const study = items.find(e => e.family === "study" && e.name === "ten_day_study" && e.mode === "write")!;
  expect(study.checkpoints).toBeGreaterThan(5);
  await page.goto("/");
  await nav(page, "Runs").click();
  await page.getByRole("button", { name: "Benchmark log" }).click();
  const panel = page.getByRole("dialog", { name: "Benchmark log" });
  for (const entry of [run, study]) {
    if (entry === study) await panel.getByRole("button", { name: /^Studies/ }).click();
    await panel.getByRole("searchbox").fill(entry.id);
    await panel.locator(`#logged-${entry.first}`).click();
    const checkpoints = panel.locator(".checkpoint-panel");
    await checkpoints.getByText("Saved checkpoints", { exact: false }).first().click();
    const slider = checkpoints.getByRole("slider", { name: "Saved checkpoint" });
    const raw = checkpoints.getByRole("link", { name: "Save entry" });
    const data = await get<{ items: Sample[] }>(request, `/api/benchmarks/${entry.first}/timeline`);
    const total = checkpoints.getByRole("combobox", { name: "Checkpoint total" });
    const readout = checkpoints.locator(".checkpoint-bar strong");
    await slider.press("Home");
    await expect(raw).toHaveAttribute("href", `/api/benchmarks/${entry.first}.json`);
    await expect(checkpoints.getByRole("button", { name: "Previous checkpoint" })).toBeDisabled();
    const index = data.items.findIndex((e, i) => i > 3 && e.plays && e.attempts && e.through);
    expect(index).toBeGreaterThan(3);
    for (let i = 0; i < index; i++) await slider.press("ArrowRight");
    const sample = data.items[index];
    await expect(raw).toHaveAttribute("href", `/api/benchmarks/${sample.sequence}.json`);
    await expect(slider).toHaveValue(String(index + 1));
    const expected = (value: number) => value.toLocaleString("en-US");
    await expect(readout).toHaveText(expected(sample.through!));
    await total.selectOption("plays");
    await expect(readout).toHaveText(expected(sample.plays!));
    await total.selectOption("attempts");
    await expect(readout).toHaveText(expected(sample.attempts!));
    if (entry === run) {
      await total.selectOption("skipped");
      await expect(readout).toHaveText(expected(8 * sample.plays! - sample.attempts!));
    }
    await checkpoints.getByRole("button", { name: "Previous checkpoint" }).click();
    await expect(raw).toHaveAttribute("href", `/api/benchmarks/${data.items[index - 1].sequence}.json`);
    await checkpoints.getByRole("button", { name: "Next checkpoint" }).click();
    await expect(raw).toHaveAttribute("href", `/api/benchmarks/${sample.sequence}.json`);
    const a11y = await new AxeBuilder({ page }).include(".checkpoint-panel")
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
    expect(a11y.violations.map(issue => [issue.id, issue.nodes[0].failureSummary])).toEqual([]);
    await checkpoints.getByRole("button", { name: "Latest checkpoint" }).click();
    await expect(checkpoints.getByRole("button", { name: "Next checkpoint" })).toBeDisabled();
    if (entry === run) await expect(raw).toHaveAttribute("href", `/api/benchmarks/${entry.latest}.json`);
    await panel.getByRole("button", { name: /^Back to / }).click();
  }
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
    const standing = correct < 5 ? `${5 - correct} short` : correct > 6 ? `${correct - 6} over` : "In range";
    const pick = readers.getByRole("button", {
      name: `${label} ${correct} / 8 ${standing}`, exact: true,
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
    await expect(page.getByRole("heading", { name: "Current affairs attempts" })).toBeVisible();
    await versions.getByRole("button", { name: "Learning" }).click();
    await expect(page.getByRole("heading", { name: "Creator update" })).toBeVisible();
  }
});

test("scrubbing the replay keeps the board, crossings and solved count on the same entry", async ({ page, saved }) => {
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.goto("/");
  const position = page.getByRole("slider", { name: "Replay position" });
  const pace = page.getByRole("slider", { name: "Adjust replay speed" });
  const speed = page.getByRole("combobox", { name: "Playback speed" });
  const active = page.getByRole("region", { name: "Current attempt" });
  const chapters = page.getByRole("group", { name: "Jump to an entry" });
  await expect(position).toBeInViewport({ ratio: 1 });
  await expect(page.getByRole("heading", { name: "Final scores" })).toBeVisible();
  await pace.press("ArrowRight");
  await expect(speed).toHaveValue("1.25");
  await speed.selectOption("0.75");
  await expect(pace).toHaveValue("0.75");
  await position.press("Home");
  await expect(page.locator(".board .letter")).toHaveCount(0);
  let solved = 0;
  const attempts = saved.trace.audits.sports_fan.attempts;
  for (const [index, move] of attempts.entries()) {
    await position.press("ArrowRight");
    await expect(position).toHaveValue(String(index + 1));
    await expect(chapters.locator('[aria-current="step"]')).toContainText(move.word);
    await expect(page.locator(".board .selected")).toHaveCount(move.pattern.length);
    const letters = await active.locator(".guess-tiles > span").allTextContents();
    expect(letters.map(c => c || ".").join("")).toEqual(move.guess || move.pattern);
    await expect(active.locator(".crossed")).toHaveCount(move.pattern.replaceAll(".", "").length);
    if (move.hit) solved++;
    await expect(active).toContainText(`${solved} solved so far`);
    await expect(page.locator(".move-row.current .forecast-column")).toContainText(
      (100 * saved.trace.choice.forecast.sports_fan.word_probs[move.word]).toFixed(1) + "%");
  }
  await position.press("End");
  await expect(position).toHaveValue("8");
  if (attempts.length < 8) await expect(active).toContainText("Skipped after stopping");
  await page.getByRole("button", { name: "Show solution" }).click();
  await expect(page.locator(".board .letter")).toHaveCount(saved.trace.puzzle.grid.join("").replaceAll("#", "").length);
  await position.press("Home");
  await expect(page.getByRole("button", { name: "Show solution" })).toHaveAttribute("aria-pressed", "false");
  await expect(page.locator(".board .letter")).toHaveCount(0);
  if (saved.trace.control) {
    await position.press("ArrowRight");
    await page.getByRole("button", { name: "Show solution" }).click();
    await page.getByRole("group", { name: "Creator version" }).getByRole("button", { name: "Control" }).click();
    await expect(page.getByRole("heading", { name: "Fixed control" })).toBeVisible();
    await expect(position).toHaveValue("1");
    await expect(speed).toHaveValue("0.75");
    await expect(page.getByRole("button", { name: "Show solution" })).toHaveAttribute("aria-pressed", "false");
    await expect(chapters.locator('[aria-current="step"]')).toContainText(saved.trace.control.audits.sports_fan.attempts[0].word);
  }
});

test("a running replay waits while help, grid search or the source is open", async ({ page, saved }) => {
  await page.clock.install();
  await page.goto("/#replay/" + saved.mark);
  const attempt = page.getByRole("region", { name: "Current attempt" });
  const dialog = page.getByRole("dialog");
  await page.getByRole("button", { name: "Restart replay" }).click();
  await page.getByLabel("Playback speed").selectOption("0.5");
  await page.getByRole("button", { name: "Play replay" }).click();
  await expect(attempt).toContainText("Attempt 1 of");
  await page.getByRole("button", { name: "How it works" }).click();
  await expect(dialog).toBeVisible();
  await page.clock.fastForward(5000);
  await page.keyboard.press("Escape");
  await expect(attempt).toContainText("Attempt 1 of");
  await page.getByRole("button", { name: "Grid search" }).click();
  const source = dialog.getByRole("button", { name: "Source article" });
  await expect(source).toBeVisible();
  await page.clock.fastForward(5000);
  await source.click();
  await expect(dialog).toBeVisible();
  await expect(source).toHaveCount(0);
  await page.clock.fastForward(5000);
  await page.keyboard.press("Escape");
  await expect(attempt).toContainText("Attempt 1 of");
  await page.clock.fastForward(4500);
  await expect(attempt).toContainText("Attempt 2 of");
});

test("grid construction puts each word on the exact saved squares in search order", async ({ page, saved }) => {
  await page.goto("/#replay/" + saved.mark);
  const drawer = page.getByRole("dialog", { name: "How the grid was built" });
  const trigger = page.getByRole("button", { name: "Grid search" });
  for (const result of [saved.trace, saved.trace.control]) {
    if (!result) continue;
    const control = result === saved.trace.control;
    if (control) {
      await page.getByRole("button", { name: "Control", exact: true }).click();
      await expect(page.getByRole("heading", { name: "Fixed control" })).toBeVisible();
    }
    const reply = page.waitForResponse(r => r.url().endsWith((control ? "/control" : "") + "/placements"));
    await trigger.click();
    const trace: Placement = await (await reply).json();
    expect(trace.steps).toHaveLength(8);
    expect(trace.layout_id).toBe(result.choice.layout_id);
    expect(trace.steps[7].node).toBe(trace.selected_at);
    expect(trace.selected_at).toBeLessThanOrEqual(trace.nodes);
    const grid = drawer.getByRole("img", { name: /^Grid after/ });
    const visits = drawer.getByRole("group", { name: "Placement order" }).getByRole("button");
    const expected = Array<string>(81).fill("#");
    let before = 0;
    for (const [index, step] of trace.steps.entries()) {
      const word = result.choice.words.find(w => w.id === step.word)!;
      expect(step.node).toBeGreaterThan(before);
      before = step.node;
      await visits.nth(index).click();
      await expect(drawer.locator(".placement-detail h3")).toHaveText(word.clue);
      slotPath(word).forEach((k, i) => { expected[k] = word.answer[i]; });
      expect(await grid.locator(":scope > span").evaluateAll(cols =>
        cols.map(c => c.querySelector(".letter")?.textContent || "#").join(""))).toBe(expected.join(""));
    }
    expect(expected.join("")).toBe(result.puzzle.grid.join(""));
    await expect(drawer.locator(".connection-ok")).toContainText(result.choice.crossings + " crossings");
    await page.keyboard.press("ArrowLeft");
    await expect(visits.nth(6)).toHaveAttribute("aria-current", "step");
    const seek = drawer.getByRole("slider", { name: "Placement step" });
    await expect(seek).toHaveValue("7");
    await seek.press("Home");
    await expect(visits.first()).toHaveAttribute("aria-current", "step");
    await seek.press("End");
    await expect(visits.last()).toHaveAttribute("aria-current", "step");
    await drawer.getByRole("slider", { name: "Adjust placement speed" }).press("End");
    await expect(drawer.getByRole("combobox", { name: "Construction speed" })).toHaveValue("3");
    await drawer.getByText("How the search worked").click();
    const audit = await new AxeBuilder({ page }).include("dialog")
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
    expect(audit.violations.map(v => [v.id, v.nodes[0].target, v.nodes[0].failureSummary])).toEqual([]);
    await page.keyboard.press("Escape");
    await expect(drawer).toHaveCount(0);
  }
});

test("control play, news, reveals and challenges stay on the replayed board", async ({ page, request }) => {
  const boot = await get<Boot>(request, "/api/bootstrap");
  const run = boot.runs.find(r => r.source === "reference" && r.kind === "suite" && r.config.budget === "full");
  test.skip(!run, "Requires the full reading reference");
  const rows = await get<{ items: { position: number; changed: boolean }[] }>(
    request, `/api/runs/${run!.id}/rounds?offset=0&limit=10`);
  const position = rows.items.find(row => row.changed)!.position;
  const mark = run!.id + "/" + position;
  const trace = await get<Replay>(request, `/api/runs/${run!.id}/rounds/${position}`);
  const control = trace.control!;
  const button = (name: string) => page.getByRole("button", { name, exact: true });
  const url = "/api/play/" + mark + "/control";
  const loaded = (suffix = "") => page.waitForResponse(r => r.url().endsWith(url + suffix));
  await page.goto("/#replay/" + mark);
  await button("Control").click();
  await expect(page.getByRole("heading", { name: "Fixed control" })).toBeVisible();
  const play = page.getByRole("link", { name: "Play this puzzle" });
  await expect(play).toHaveAttribute("href", "#play/" + mark + "/control");
  const response = loaded();
  await play.click();
  const game: Game = await (await response).json();
  expect(game.mask.join("")).toEqual(control.puzzle.grid.join("").replace(/[A-Z]/g, "."));
  expect(game.slots.map(w => w.clue).sort()).toEqual(control.puzzle.words.map(w => w.clue).sort());
  await expect(button("Control")).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(".paper-credit")).toContainText("Control");
  const reading = loaded("/reading?reader=sports_fan");
  await button("Reader’s news").click();
  expect((await (await reading).json()).view_hash).toBe(control.audits.sports_fan.view_hash);
  await button("Clues").click();
  await button("Reveal").click();
  await button("Whole grid").click();
  await button("Reveal all").click();
  const checked = loaded("/check");
  await button("Check 8").click();
  expect((await (await checked).json()).complete).toBe(true);
  await button("Learning").click();
  await expect(button("Learning")).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(".board .letter")).toHaveCount(0);
  await button("Control").click();
  await expect(button("Check 8")).toBeEnabled();
  await button("Reader challenge").click();
  await page.getByRole("button", { name: /^Play as Sports fan/ }).click();
  await expect(page.locator(".board .letter")).toHaveCount(0);
  for (let i = 1; i <= 3; i++) {
    await button("Blank").click();
    const turn = loaded("/challenge");
    await button("Count a miss").click();
    const result: ChallengeResult = await (await turn).json();
    expect(result.streak).toBe(i);
    if (i === 3) {
      expect(result.comparison!.solved).toBe(control.metrics.solved.sports_fan);
      expect(result.comparison!.attempts.map(m => m.guess)).toEqual(control.audits.sports_fan.attempts.map(m => m.guess));
    }
  }
  await page.getByRole("link", { name: "Watch replay" }).click();
  await expect(page.getByRole("heading", { name: "Fixed control" })).toBeVisible();
  await page.reload();
  await expect(button("Control")).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("heading", { name: "Sports attempts" })).toBeVisible();
});

test("inspect a real decision and follow the exact source passage", async ({ page, request, saved }) => {
  const { trace } = saved;
  const { rules } = await get<Boot>(request, "/api/bootstrap");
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
    const thresholds = record.getByRole("group", { name: "Reader thresholds" });
    if (attempt?.pattern.includes(".") && candidates.length) {
      await expect(thresholds.locator("b")).toHaveText([
        rules.reader.minimum_score.toFixed(3), rules.reader.minimum_lead.toFixed(3),
      ]);
      await expect(record.locator(".ranks .track i")).toHaveCount(candidates.length);
    } else await expect(thresholds).toHaveCount(0);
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

test("reader challenge keeps misses, crossings and comparison separate from free play", async ({ page, saved }) => {
  test.setTimeout(90_000);
  const words = saved.trace.puzzle.words;
  const leaks: string[] = [];
  const readings: string[] = [];
  const url = "/api/play/" + saved.mark;
  page.on("request", req => {
    const u = new URL(req.url());
    if (/^\/api\/runs\/.+\/(rounds|report)/.test(u.pathname)) leaks.push(u.pathname);
    if (u.pathname === url + "/reading") readings.push(u.searchParams.get("reader")!);
  });
  const button = (name: string) => page.getByRole("button", { name, exact: !name.startsWith("Play as ") });
  const submit = async (name: string) => {
    const sent = page.waitForResponse(r => r.url().endsWith(url + "/challenge"));
    await button(name).click();
    const response = await sent;
    expect(response.status()).toEqual(200);
    const result: ChallengeResult = await response.json();
    expect(response.request().postDataJSON().attempts).toEqual(
      result.attempts.map(({ word, guess }) => ({ word, guess })));
    if (!result.complete) expect(result.comparison).toBeNull();
    return result;
  };
  const blank = async () => { await button("Blank").click(); return submit("Count a miss"); };
  await page.goto("/#play/" + saved.mark);
  await button("Reader challenge").click();
  const sports = await submit("Play as Sports fan");
  expect(sports.attempts).toHaveLength(0);
  expect(sports.limit).toBe(3);
  await button("Reader’s news").click();
  await expect(page.locator(".fixed-reader")).toContainText("Sports fan");
  await expect(page.locator(".reading-tabs")).toHaveCount(0);
  await expect.poll(() => readings).toEqual(["sports_fan"]);
  await button("Clues").click();
  const input = page.getByRole("textbox", { name: /Your guess/ });
  expect((await blank()).streak).toBe(1);
  await expect(page.getByText("7 left", { exact: true })).toBeVisible();
  await page.reload();
  await expect(input).toBeEnabled();
  await expect(page.locator(".streak")).toContainText("1 / 3");
  const untried = await page.locator(".challenge-clues .clue-row:enabled strong").allInnerTexts();
  const remaining = words.filter(w => untried.includes(w.id));
  const crossing = remaining.flatMap(a => remaining.map(b => ({ a, b }))).find(({ a, b }) =>
    a.id !== b.id && slotPath(a).some(at => slotPath(b).includes(at)))!;
  const { a: toSolve, b: intersecting } = crossing;
  const chosen = page.locator(".challenge-clues .clue-row").filter({ hasText: toSolve.clue });
  await chosen.click();
  await input.fill(toSolve.answer.toLowerCase());
  const hit = await submit("Submit");
  expect([hit.solved, hit.streak]).toEqual([1, 0]);
  await expect(chosen).toBeDisabled();
  await expect(page.locator(".board .letter")).toHaveCount(toSolve.answer.length);
  const value = [..."ABCDEFGHIJKLMNOPQRSTUVWXYZ"].find(c => !toSolve.answer.includes(c))!;
  const intersection = slotPath(toSolve).find(at => slotPath(intersecting).includes(at))!;
  await page.locator(`.tile[data-index="${intersection}"]`).click();
  await input.fill(value.repeat(intersecting.answer.length));
  await expect(button("Submit")).toBeDisabled();
  await expect(page.locator(".contest-result")).toContainText("from a crossing");
  await input.clear();
  expect((await blank()).streak).toBe(1);
  expect((await blank()).streak).toBe(2);
  const result = await blank();
  expect(result.gave_up).toBe(true);
  expect(result.comparison!.solved).toEqual(saved.trace.metrics.solved.sports_fan);
  await expect(page.getByRole("heading", { name: "Challenge complete" })).toBeVisible();
  await expect(page.locator(".duel-table button")).toHaveCount(8);
  await expect(button("Submit")).toHaveCount(0);
  await button("Sports").click();
  if (result.comparison!.solved) await expect(page.locator(".board .letter").first()).toBeVisible();
  await button("Yours").click();
  await expect(page.locator(".board .letter")).toHaveCount(toSolve.answer.length);
  await button("Change reader").click();
  const entertainment = await submit("Play as Entertainment fan");
  expect([entertainment.limit, entertainment.attempts.length]).toEqual([4, 0]);
  for (let i = 0; i < 4; i++) await blank();
  await expect(page.locator(".duel")).toContainText("Entertainment fan");
  expect(leaks).toEqual([]);
  await page.getByRole("link", { name: "Watch replay" }).click();
  const replay = page.getByRole("group", { name: "Choose a reader to replay" });
  await expect(replay.getByRole("button", { name: /^Entertainment/ })).toHaveAttribute("aria-pressed", "true");
});

test("complete a challenge by keyboard, compare all eight and reset this reader", async ({ page, saved }) => {
  const button = (name: string) => page.getByRole("button", { name, exact: !name.startsWith("Play as ") });
  const input = page.getByRole("textbox", { name: /Your guess/ });
  const audit = async () => {
    const result = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
    expect(result.violations.map(v => [v.id, v.nodes[0].target, v.nodes[0].failureSummary])).toEqual([]);
  };
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.goto("/#play/" + saved.mark);
  await button("Reader challenge").click();
  await button("Play as Current affairs fan").waitFor();
  await audit();
  await button("Play as Current affairs fan").click();
  await expect(input).toBeFocused();
  await expect(page.locator(".streak")).toContainText("0 / 6");
  await expect(button("Blank")).toBeInViewport({ ratio: 1 });
  await audit();
  await button("Blank").press("Enter");
  await expect(button("Count a miss")).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(input).toBeFocused();
  for (let i = 0; i < 8; i++) {
    await expect(page.getByText(`${8 - i} left`, { exact: true })).toBeVisible();
    const id = await page.locator('.challenge-clues button[aria-pressed="true"] strong').innerText();
    const answer = saved.trace.puzzle.words.find(w => w.id === id)!.answer;
    await expect(input).toBeFocused();
    await page.keyboard.type(answer.toLowerCase());
    await page.keyboard.press("Enter");
  }
  await expect(page.locator(".duel > div").first()).toContainText("8 / 8");
  await expect(page.locator(".duel-table button .right:first-of-type")).toHaveCount(8);
  await expect(page.locator(".challenge-review")).toContainText("You tried every clue");
  await audit();
  await page.reload();
  await expect(page.locator(".duel > div").first()).toContainText("8 / 8");
  await button("Reset").click();
  await button("Start over").click();
  await expect(page.getByText("8 left", { exact: true })).toBeVisible();
  await expect(page.locator(".board .letter")).toHaveCount(0);
  await button("Free play").click();
  await expect(button("Reader challenge")).toBeVisible();
  await expect(page.locator(".board .letter")).toHaveCount(0);
});

test("reader news uses only the selected projection while solving", async ({ page, request, saved }) => {
  const path = `/api/play/${saved.mark}/reading?reader=`;
  const [sports, screen] = await Promise.all([
    get<Reading>(request, path + "sports_fan"),
    get<Reading>(request, path + "entertainment_fan"),
  ]);
  const leaks: string[] = [];
  const opens: string[] = [];
  page.on("request", req => {
    const { pathname, search } = new URL(req.url());
    if (/^\/api\/(news|bank|runs\/.+\/(rounds|report))/.test(pathname)) leaks.push(req.url());
    if (pathname.endsWith("/reading")) opens.push(search);
  });
  await page.goto(`/#play/${saved.mark}`);
  const tools = page.getByRole("group", { name: "Puzzle resources" });
  await expect(tools).toBeVisible();
  expect(opens).toEqual([]);
  await tools.getByRole("button", { name: "Reader’s news" }).click();
  const panel = page.getByRole("region", { name: "Reader’s news" });
  const search = panel.getByRole("searchbox");
  const counts = saved.trace.audits.sports_fan.evidence_counts;
  await expect(panel.getByRole("status")).toHaveText(`${counts.headlines} headlines · ${counts.full_articles} full articles`);
  await panel.getByText("What can this reader see?").click();
  await expect(panel.getByRole("button", { name: /Copy reader input/i })).toHaveAttribute(
    "title", saved.trace.audits.sports_fan.view_hash);
  expect(sports.view_hash).toBe(saved.trace.audits.sports_fan.view_hash);
  expect(screen.view_hash).toBe(saved.trace.audits.entertainment_fan.view_hash);
  await panel.getByRole("button", { name: "Next page" }).click();
  await expect(panel.getByRole("button", { name: "Previous page" })).toBeEnabled();
  // Derive a sports-only word without loading the key or unrestricted news in the page.
  const fold = (s: string) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
  const other = fold(screen.reading.map(row => row.title + "\n" + (row.body || "")).join("\n"));
  const words = fold(sports.reading.map(row => row.body || "").join("\n")).match(/[a-z]{5,}/g) || [];
  const unique = words.find(t => !other.includes(t));
  if (!unique) throw new Error("This edition has no distinct sports detail");
  await search.fill(unique.toUpperCase());
  const first = panel.locator(".news-body").first();
  await expect(first).toBeVisible();
  await first.locator("summary").click();
  await expect(first.locator("p mark").first()).toBeVisible();
  await panel.getByRole("button", { name: "Entertainment", exact: true }).click();
  await expect(panel.getByText(/No match in this reader/)).toBeVisible();
  await expect(search).toHaveValue(unique.toUpperCase());
  await panel.getByRole("button", { name: "Clear search" }).click();
  await panel.getByRole("button", { name: "Full text only" }).click();
  await expect(panel.getByRole("status")).toContainText(`${saved.trace.audits.entertainment_fan.evidence_counts.full_articles} match`);
  await expect(panel.getByText("Headline only")).toHaveCount(0);
  await panel.getByRole("button", { name: "Current affairs", exact: true }).click();
  await panel.getByText("What can this reader see?").click();
  await expect(panel.getByRole("button", { name: /Copy reader input/i })).toHaveAttribute(
    "title", saved.trace.audits.current_affairs_fan.view_hash);
  expect(opens).toEqual(PEOPLE.map(who => "?reader=" + who));
  for (const width of [1440, 1024, 790, 620, 390, 320]) {
    await page.setViewportSize({ width, height: 812 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  }
  const audit = await new AxeBuilder({ page }).withTags([
    "wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa",
  ]).analyze();
  expect(audit.violations.map(v => [v.id, v.nodes[0].target])).toEqual([]);
  await panel.getByRole("button", { name: /Return to grid/ }).click();
  await expect(page.locator(".board-input")).toBeFocused();
  await page.keyboard.press("R");
  await tools.getByRole("button", { name: "Clues", exact: true }).click();
  await expect(page.getByRole("button", { name: /^(?:\d+ )?R, row /i })).toHaveCount(1);
  expect(leaks).toEqual([]);
});

test("News opens on the current edition and links back to the selected board", async ({ page, saved, request }) => {
  const { trace, mark } = saved;
  await page.goto("/#replay/" + mark);
  const newsLink = nav(page, "News");
  const replayLink = nav(page, "Replay");
  await expect(newsLink).toHaveAttribute("href", "#news/" + mark + "/" + trace.date);
  if (trace.control) {
    await page.getByRole("group", { name: "Creator version" }).getByRole("button", { name: "Control" }).click();
    await expect(newsLink).toHaveAttribute("href", "#news/" + mark + "/" + trace.date + "/control");
  }
  await newsLink.click();
  await expect(page.getByLabel("Edition", { exact: true })).toHaveValue(trace.date);
  await expect(replayLink).toHaveAttribute("href", "#replay/" + mark + (trace.control ? "/control" : ""));
  await replayLink.click();
  if (trace.control) await expect(page.getByRole("heading", { name: "Fixed control" })).toBeVisible();
  await nav(page, "Learning").click();
  await page.getByText("Search inputs and reproducibility", { exact: true }).click();
  const read = page.getByRole("link", { name: /^Read [\d,]+ articles/ });
  await expect(read).toHaveAttribute("href", "#news/" + mark + "/" + trace.date);
  await read.click();
  await expect(replayLink).toHaveAttribute("href", "#replay/" + mark);
  const { runs } = await get<Boot>(request, "/api/bootstrap");
  const suite = runs.find(r => r.kind === "suite" && r.done >= 10 && (r.config.blocks?.length || 0) > 1);
  if (suite) {
    const row = await get<Replay>(request, "/api/runs/" + suite.id + "/rounds/9");
    await page.goto("/#news/" + suite.id + "/9");
    await expect(page.getByLabel("Edition", { exact: true })).toHaveValue(row.date);
  }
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

test("learning shows the recorded counts and per-reader forecast", async ({ page, saved, request }) => {
  const { trace } = saved;
  const { rules } = await get<Boot>(request, "/api/bootstrap");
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
    const chart = page.getByRole("group", { name: "Probabilities by solved count" });
    const bars = chart.getByRole("button");
    const actual = trace.metrics.solved[who];
    await expect(bars).toHaveCount(9);
    await expect(bars.nth(actual)).toHaveAttribute("aria-pressed", "true");
    const prior = trace.choice.frozen_forecast[who].distribution;
    const peak = Math.max(...forecast.distribution, ...prior);
    const changed = prior.some((v, i) => Math.abs(v - forecast.distribution[i]) > 1e-12);
    const heights = await bars.locator("span i").evaluateAll(nodes =>
      nodes.map(el => parseFloat((el as HTMLElement).style.height)));
    const ticks = await bars.locator("em").evaluateAll(nodes =>
      nodes.map(el => parseFloat((el as HTMLElement).style.bottom)));
    expect(ticks.length).toBe(changed ? 9 : 0);
    for (const [i, v] of forecast.distribution.entries()) {
      expect(heights[i]).toBeCloseTo(100 * v / peak, 3);
      if (changed) expect(ticks[i]).toBeCloseTo(100 * prior[i] / peak, 3);
    }
    await page.getByText("How was this chance calculated?", { exact: true }).click();
    const sequence = page.getByRole("list", { name: "Forecast sequence" });
    await bars.first().click();
    await expect(sequence.getByRole("listitem")).toHaveText(forecast.order.map((id, i) =>
      id + (i < rules.limits[who] ? "Miss" : "Untried")));
    const next = page.getByRole("button", { name: "Less likely sequence" });
    await expect(next).toBeDisabled();
    await bars.nth(5).click();
    await next.click();
    await expect(page.getByText(/^Sequence 2 of /)).toBeVisible();
    await page.getByRole("button", { name: "More likely sequence" }).click();
    await bars.last().click();
    await expect(sequence.getByRole("listitem")).toHaveText(forecast.order.map(id => id + "Hit"));
    await expect(next).toBeDisabled();
    await page.getByRole("button", { name: "Actual " + actual, exact: true }).click();
    await expect(bars.nth(actual)).toHaveAttribute("aria-pressed", "true");
  }
  const audit = await new AxeBuilder({ page }).include(".forecast")
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(audit.violations.map(v => [v.id, v.nodes[0].target, v.nodes[0].failureSummary])).toEqual([]);
});

test("benchmark sliders preserve exact counts, article budgets and safe input boundaries", async ({ page, request }) => {
  const { rules, library } = await get<Boot>(request, "/api/bootstrap");
  test.skip(!library.blocks.length, "Requires a five-date practice block");
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.goto("/");
  await page.getByRole("button", { name: "Run tests" }).click();
  const panel = page.getByRole("dialog", { name: "Run tests" });
  const press = (name: string) => panel.getByRole("button", { name, exact: true }).click();
  const slider = (name: string) => panel.getByRole("slider", { name, exact: true });
  const input = (name: string) => panel.getByRole("spinbutton", { name, exact: true });
  const run = panel.getByRole("button", { name: "Run benchmark" });
  await press("Benchmark");
  const trials = input("Five-round trials");
  await slider("Trial count").press("End");
  await expect(trials).toHaveValue(String(rules.max_trials));
  await slider("Trial count").press("ArrowLeft");
  await expect(trials).toHaveValue(String(rules.max_trials - 1));
  await trials.fill(String(rules.max_trials + 1));
  await expect(run).toBeDisabled();
  await trials.fill("2345");
  await expect(slider("Trial count")).toHaveAttribute("aria-valuetext", "2,345 trials");
  await expect(panel.getByText("11,725 puzzles + 11,725 controls")).toBeVisible();
  await slider("Trial count").press("PageUp");
  await expect(trials).toHaveValue("5000");
  await slider("Trial count").press("PageDown");
  await expect(trials).toHaveValue("1000");
  await slider("Trial count").press("Home");
  await expect(trials).toHaveValue("1");
  await press("Up to 10");
  const days = library.editions.filter(day => library.blocks[0].includes(day.date));
  const counts = TOPICS.map(topic => days.reduce((sum, d) => sum + Math.min(10, d.counts[topic]), 0));
  await expect(panel.locator(".topic-counts b")).toHaveText(counts.map(String));
  await panel.getByText("Sampling settings", { exact: true }).click();
  await slider("Layouts per puzzle").press("End");
  await expect(input("Layout sample")).toHaveValue(String(library.settings.layout_limit));
  await input("Layout sample").fill("0");
  await expect(run).toBeDisabled();
  await slider("Layouts per puzzle").press("End");
  await slider("Search interval").press("Home");
  await expect(input("Trials per grid search")).toHaveValue("0");
  await expect(panel.getByText(/Keep the first set of layouts/)).toBeVisible();
  await input("Trials per grid search").fill("874");
  await slider("Search interval").press("ArrowRight");
  await expect(input("Trials per grid search")).toHaveValue("875");
  await input("Seed").fill(String(rules.max_seed + 1));
  await expect(run).toBeDisabled();
  await input("Seed").fill(String(rules.max_seed));
  await expect(run).toBeEnabled();
  await expect(run).toBeInViewport({ ratio: 1 });
  const audit = await new AxeBuilder({ page }).include("dialog[open]")
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(audit.violations.map(v => [v.id, v.nodes[0].target])).toEqual([]);
  await page.keyboard.press("Escape");
  await expect(panel).toHaveCount(0);
});

test("run history compares the recorded score bands and jumps to the exact selected puzzle", async ({ page, request }) => {
  const boot = await get<Boot>(request, "/api/bootstrap");
  const suite = boot.runs.find(r => r.kind === "suite" && r.done > 15 && !r.unavailable && r.source === "reference");
  test.skip(!suite, "Requires a saved benchmark of at least 16 puzzles");
  const run = await get<RunDetail>(request, `/api/runs/${suite!.id}`);
  await page.goto(`/#runs/${run.id}/1`);
  const chart = page.getByRole("region", { name: "Plays by score" });
  for (const [i, [low, high]] of [[0, 4], [5, 6], [7, 8]].entries()) {
    await chart.getByRole("button").nth(i).click();
    const expected = PEOPLE.flatMap(who => {
      const pair = run.summary!.personas![who]!;
      return [pair.adaptive, pair.control].map(side => {
        const count = side.solved_histogram.slice(low, high + 1).reduce((sum, v) => sum + v, 0);
        return (count / side.plays * 100).toFixed(1) + "%";
      });
    });
    await expect(chart.locator(".score-share b")).toHaveText(expected);
  }
  const position = page.getByRole("slider", { name: "Saved puzzle number" });
  const input = page.getByRole("spinbutton", { name: "Jump to puzzle" });
  await position.press("End");
  await expect(input).toHaveValue(String(run.done));
  await input.fill("13");
  await expect(position).toHaveValue("13");
  await position.press("ArrowLeft");
  await expect(input).toHaveValue("12");
  await page.getByRole("button", { name: "Go", exact: true }).click();
  await expect(page).toHaveURL(new RegExp(`#replay/${run.id}/12$`));
  await expect(page.locator(".choose")).toContainText("Trial 3 · Round 2");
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

test("benchmark log searches every revision, opens both scores and drills into previous studies", async ({ page, request }) => {
  test.setTimeout(90_000);
  const log = await get<{ counts: Record<string, number>; items: {
    id: string; journal_id?: string; origin?: string; through?: number; config?: { budget: string }
  }[] }>(request, "/api/benchmarks");
  const entry = log.items.find(e => e.origin === "baseline" && e.config?.budget === "full");
  expect(entry?.through).toEqual(50000);
  await page.goto("/");
  await nav(page, "Runs").click();
  await page.getByRole("button", { name: "Benchmark log" }).click();
  const panel = page.getByRole("dialog", { name: "Benchmark log" });
  await expect(panel.getByRole("link", { name: /JSON ·/ })).toHaveAttribute("href", "/api/benchmarks.json");
  await panel.getByRole("searchbox").fill(entry!.id);
  await panel.getByRole("button", { name: /10,000 trials · all news/ }).click();
  await panel.getByRole("spinbutton", { name: "Jump to puzzle" }).fill("49999");
  await panel.getByRole("button", { name: "Go", exact: true }).click();
  const scores = panel.locator(".archive-scores");
  await expect(scores.getByText(/^#49,999/)).toBeVisible();
  await expect(scores.locator("details")).toHaveCount(2);
  const results = await get<{ items: (number | number[])[][] }>(request, `/api/benchmarks/${entry!.id}/rounds?offset=49998&limit=2`);
  await expect(scores.locator("details").first().locator(".triplet > span"))
    .toHaveText(results.items[0].slice(3, 5).flat().map(String));
  await scores.locator("summary").first().click();
  await expect(scores.locator("details[open]").getByText("Trial · round")).toBeVisible();
  const fit = async () => {
    const width = await panel.locator(".sheet-body").evaluate(el => el.scrollWidth - el.clientWidth);
    expect(width).toBeLessThanOrEqual(1);
  };
  await page.setViewportSize({ width: 320, height: 720 });
  await fit();
  await panel.getByRole("button", { name: "Back to runs" }).click();
  await panel.getByRole("button", { name: /^Studies/ }).click();
  await panel.getByRole("searchbox").fill("reading_counts");
  await expect(panel.locator(".archive-list li")).toHaveCount(2);
  await panel.getByRole("button", { name: /Reading counts.*1f09a9d/ }).click();
  await panel.getByText("Result", { exact: true }).click();
  await expect(panel.getByRole("link", { name: "Save entry" })).toBeVisible();
  await fit();
  await panel.getByRole("button", { name: "Back to studies" }).click();
  await panel.getByRole("button", { name: /^Checks/ }).click();
  await fit();
  await page.keyboard.press("Escape");
  await expect(panel).toHaveCount(0);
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

test("included results match the saved experiments, metrics and verified files", async ({ page, request }) => {
  const overview = await get<Overview>(request, "/api/results");
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Puzzle replay" })).toBeVisible();
  const button = page.getByRole("button", { name: "Study results", exact: true });
  const suites = overview.experiments.filter(e => e.kind === "suite");
  if (!overview.experiments.length) {
    await expect(button).toHaveCount(0);
    return;
  }
  await button.click();
  const sheet = page.getByRole("dialog", { name: "Study results" });
  await expect(sheet.locator(".study")).toBeVisible();
  const tab = async (name: string) => {
    const choice = sheet.getByRole("button", { name, exact: true });
    if (await choice.count()) await choice.click();
  };
  const fit = async () => {
    for (const width of [620, 320]) {
      await page.setViewportSize({ width, height: 760 });
      expect(await sheet.locator(".sheet-body").evaluate(el => el.scrollWidth - el.clientWidth)).toBe(0);
    }
    await page.setViewportSize({ width: 1366, height: 900 });
    const check = await new AxeBuilder({ page }).include("dialog")
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
    expect(check.violations.map(v => [v.id, v.nodes[0].target])).toEqual([]);
  };
  if (overview.experiments.some(e => e.kind !== "suite")) {
    for (const exp of overview.experiments.filter(e => e.kind !== "suite")) {
      for (const row of exp.rows) {
        const link = sheet.locator(`a[href="#replay/${exp.id}/${row.position}"]`);
        await expect(link).toHaveCount(1);
        await expect(link.locator("span.in")).toHaveCount(row.in_band);
      }
    }
    if (overview.transfer) {
      const { summary, digest } = overview.transfer;
      const extra = sheet.getByRole("group", { name: "Extra dates" });
      await sheet.getByText("Compare forecasts and scores", { exact: true }).click();
      const methods = sheet.getByRole("group", { name: "Compare the five groups with" });
      for (const [index, active] of [summary.overall, ...Object.values(summary.dates)].entries()) {
        await extra.getByRole("button").nth(index).click();
        await expect(sheet.locator(".transfer-bars b")).toHaveText(
          (["groups", "access", "overall", "fixed"] as const).map(k => active.arms[k].mean_distance.toFixed(4)));
        for (const [i, key] of (["access", "overall", "fixed"] as const).entries()) {
          await methods.getByRole("button").nth(i).click();
          await expect(sheet.locator(".transfer-detail tbody").first().locator("tr").first().locator("td"))
            .toHaveText([active.arms.groups, active.arms[key]].map(v => v.joint.toLocaleString("en-US")));
        }
      }
      const log = await get<{ rows: unknown[]; digest: string }>(request, "/api/results/transfer.json");
      expect(log.rows).toHaveLength(summary.overall.pairs);
      expect(log.digest).toBe(digest);
      await expect(sheet.locator(".transfer-detail a[href^='#news/']")).toHaveCount(2);
      await sheet.getByText("Compare forecasts and scores", { exact: true }).click();
    }
    await fit();
  }
  if (suites.length) {
    await tab("Benchmarks");
    await expect(sheet.locator(".budget-group")).toHaveCount(suites.length);
    for (const metric of ["All three", "Prediction error", "Distance"]) {
      await tab(metric);
      for (const suite of suites) {
        const group = sheet.locator(".budget-group").filter({ has: page.locator(`a[href^="#learning/${suite.id}/"]`) });
        const pair = suite.summary.matched!;
        await expect(group.locator(".budget-row b")).toHaveText([pair.adaptive, pair.control].map((side, i) => (
          metric === "Distance" ? side.mean_distance.toFixed(4) : metric === "Prediction error" ?
            (i ? pair.adaptive.frozen_brier! : side.brier).toFixed(4) : (100 * (side.all_in_band / pair.pairs)).toFixed(1) + "%"
        )));
      }
    }
    await sheet.getByText("Counts and settings", { exact: true }).click();
    await fit();
  }
  if (overview.studies) {
    const studies = overview.studies;
    await tab("Studies");
    const panel = sheet.locator(".explore-study");
    await expect(panel.getByRole("heading", { name: "What if learning continued?" })).toBeVisible();
    const choices = ["Continue vs freeze", "Continue vs restart", "Freeze vs fixed"] as const;
    for (const [i, key] of (["AB", "AC", "BD"] as const).entries()) {
      await tab(choices[i]);
      const pair = studies.ten.contrasts[key];
      await expect(panel.locator(".study-delta b").last()).toContainText(pair.mean_distance_delta.toFixed(3));
      const dates = panel.getByRole("group", { name: "Distance change by date" }).getByRole("button");
      await expect(dates).toHaveCount(Object.keys(pair.by_date).length);
      await dates.last().click();
      await expect(dates.last()).toHaveAttribute("aria-pressed", "true");
    }
    await fit();
    await tab("By date");
    await expect(panel.locator(".changes button")).toHaveCount(8);
    await tab("Readers");
    await expect(panel.locator(".changes button")).toHaveCount(3);
    await panel.locator(".changes button").last().click();
    await expect(panel.locator("td.inside").last()).toHaveText(
      studies.breakdown.readers.current_affairs_fan.adaptive.in_band.toLocaleString("en-US"));
    await fit();
    await tab("Five rates");
    if (studies.rates) {
      const { overall, readers, dates } = studies.rates;
      const switches = panel.getByRole("switch");
      await expect(switches).toHaveCount(5);
      const selection = panel.locator(".study-delta b").nth(1);
      await panel.getByRole("button", { name: "None", exact: true }).click();
      let current = 0;
      for (let i = 0; i < 32; i++) {
        // Adjacent Gray codes differ in a single switch. Check every combination once.
        const next = i ^ (i >> 1);
        if (i) await switches.nth(Math.log2(current ^ next)).click();
        current = next;
        const row = overall.masks[current];
        await expect(selection).toHaveText((row.distance / overall.plays).toFixed(4));
        await expect(panel.locator("td.inside").last()).toHaveText(row.in_band.toLocaleString("en-US"));
      }
      await panel.getByRole("button", { name: "All", exact: true }).click();
      const pick = panel.getByRole("combobox", { name: "Decisions to compare" });
      for (const [key, group] of Object.entries({ ...readers, ...dates })) {
        await pick.selectOption(key);
        await expect(selection).toHaveText((group.masks[31].distance / group.plays).toFixed(4));
      }
      await pick.selectOption("all");
      await panel.getByText("Average across all 120 switch orders").click();
      await expect(panel.locator("details[open] tbody tr")).toHaveCount(5);
      const audit = await new AxeBuilder({ page }).include("dialog")
        .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
      expect(audit.violations.map(v => [v.id, v.nodes[0].target])).toEqual([]);
      await tab("Prediction error");
    }
    await expect(panel.locator(".changes button")).toHaveCount(5);
    await panel.locator(".changes button").last().click();
    await expect(panel.locator("tbody td").last()).toHaveText(
      studies.breakdown.forecast.groups.headline_indirect.updated_brier_all_rounds?.toFixed(5) ?? "No attempts");
    await fit();
    await tab("More news");
    await expect(panel.locator("blockquote")).toHaveText(studies.reading.example.clue);
    await panel.getByRole("button", { name: "Sports", exact: true }).click();
    await expect(panel.locator(".inside").last()).toHaveText(
      String(studies.reading.totals.full.sports_fan.in_band));
    await fit();
    await tab(studies.orders ? "Clues" : "Clue swap");
    await expect(panel.locator("blockquote")).toHaveText([
      studies.variants.example.arms.indirect.clue, studies.variants.example.arms.direct.clue,
    ]);
    await fit();
    await tab("Revisions");
    await panel.getByRole("button", { name: "Up to 100" }).click();
    await expect(panel.locator("table").first().locator("tbody td").last()).toHaveText(
      studies.revisions.registered["100"].learning.toFixed(3));
    await panel.getByText("Inputs and distinct decisions", { exact: true }).click();
    await panel.getByText("Check this study", { exact: true }).click();
    const evidence = await request.get("/api/results/studies.json");
    expect(evidence.status()).toBe(200);
    expect(evidence.headers()["content-disposition"]).toContain("studies.json");
    expect(await evidence.json()).toEqual(studies);
    await fit();
  } else {
    await expect(sheet.getByRole("button", { name: "Studies", exact: true })).toHaveCount(0);
  }
  if (overview.files.length) {
    await tab("Files");
    for (const file of overview.files) {
      const url = "/api/results/" + file;
      const link = sheet.locator(`a[download][href="${url}"]`);
      await expect(link).toBeVisible();
      const response = await request.get(url);
      expect(response.status()).toBe(200);
      expect(response.headers()["content-disposition"]).toContain(file);
      expect((await response.body()).length).toBeGreaterThan(1);
    }
    if (overview.files.includes("submission.zip")) {
      test.setTimeout(300_000);
      const finals = overview.experiments.find(e => e.kind === "finals")!;
      const latest = finals.rows.at(-1)!.date;
      const day = 24 * 60 * 60 * 1000;
      expect(Date.parse(finals.send_date!) - Date.parse(latest)).toBe(day);
      const note = sheet.locator("p").filter({ hasText: "Prepared for" });
      await expect(note.locator("time").first()).toHaveAttribute("datetime", finals.send_date!);
      await expect(note.locator("time").last()).toHaveAttribute("datetime", latest);
      const before = await get<{ items: Run[] }>(request, "/api/runs");
      await sheet.getByRole("button", { name: "Run local check" }).click();
      await expect(sheet.getByRole("heading", { name: "All checks passed" })).toBeVisible({ timeout: 240_000 });
      await expect(sheet.getByRole("list", { name: "Verification steps" }).getByRole("listitem")).toHaveCount(5);
      const after = await get<{ items: Run[] }>(request, "/api/runs");
      expect(after.items).toEqual(before.items);
      await expect(sheet.getByRole("button", { name: "Check again" })).toBeEnabled();
    }
    await fit();
  }
  await page.keyboard.press("Escape");
  await expect(sheet).toHaveCount(0);
  await page.setViewportSize({ width: 320, height: 720 });
  await page.getByRole("button", { name: "How it works", exact: true }).click();
  await page.getByRole("button", { name: "Study results and files" }).click();
  await expect(sheet).toBeVisible();
  const rates = overview.studies?.rates;
  if (rates?.first_alternative) {
    await page.setViewportSize({ width: 1440, height: 900 });
    // Reopening through Help remounts the dialog before the results request
    // finishes. Both controls are required when this measured choice exists.
    await sheet.getByRole("button", { name: "Studies", exact: true }).click();
    await sheet.getByRole("button", { name: "Five rates", exact: true }).click();
    const position = rates.first_alternative;
    await sheet.getByRole("link", { name: /Inspect the first choice/ }).click();
    await expect(sheet).toHaveCount(0);
    const captured = page.waitForResponse(r => r.url().endsWith(`/rounds/${position}/rates`));
    await page.getByRole("button", { name: "Try the rates" }).click();
    const data: Decision = await (await captured).json();
    expect(data.measured?.scores).toHaveLength(32);
    expect(data.measured?.boards).toBeGreaterThanOrEqual(3);
    const panel = page.getByRole("dialog", { name: "What shaped this puzzle?" });
    const alternative = data.picks.findIndex(({ id }, i) =>
      !(i & ~data.enabled) && id !== data.picks[0].id && id !== data.picks[31].id);
    expect(alternative).toBeGreaterThan(0);
    await panel.getByRole("button", { name: "Initial", exact: true }).click();
    for (let i = 0; i < 5; i++) {
      if (alternative & (1 << i)) await panel.getByRole("switch").nth(i).click();
    }
    await expect(panel.getByText("Alternative puzzle")).toBeVisible();
    await expect(panel.locator(".decision-reader > span:last-child")).toHaveText(
      PEOPLE.map(who => String(data.measured!.scores[alternative][who])));
    await expect(panel.locator(".decision-diff")).toContainText("All 32 settings have recorded scores");
  }
});
