import AxeBuilder from "@axe-core/playwright";
import { expect, test as base, type APIRequestContext, type Locator, type Page } from "@playwright/test";
import type { Decision } from "../components/decision";
import type { Feedback } from "../components/feedback";
import { CELLS, PEOPLE, type Boot, type Replay } from "../lib/model";

const test = base.extend<{ calls: string[] }>({
  calls: async ({ baseURL, context }, run) => {
    const origin = new URL(baseURL!).origin;
    const errors: string[] = [], calls: string[] = [];
    context.on("weberror", event => errors.push(event.error().message));
    context.on("console", event => {
      if (event.type() === "error" || /hydrat|server[- ]render|useLayoutEffect/i.test(event.text())) errors.push(event.text());
    });
    await context.route("**/*", route => {
      const req = route.request(), url = new URL(req.url());
      if (url.origin === origin && ["GET", "HEAD"].includes(req.method())) {
        if (url.pathname.includes("/feedback")) calls.push(url.pathname);
        return route.continue();
      }
      errors.push(`Blocked ${req.method()} ${req.url()}`);
      return route.abort();
    });
    await context.routeWebSocket(/.*/, socket => {
      errors.push(`Blocked ${socket.url()}`);
      return socket.close();
    });
    await run(calls);
    expect(errors).toEqual([]);
  },
});

async function get<T>(request: APIRequestContext, url: string): Promise<T> {
  const response = await request.get(url, { maxRedirects: 0 });
  expect(response.status(), url).toBe(200);
  return response.json();
}

async function practice(request: APIRequestContext, budget: "10" | "full", position: number) {
  const boot = await get<Boot>(request, "/api/bootstrap");
  const suite = boot.runs.find(r => r.source === "reference" && r.kind === "suite" &&
    r.config.budget === budget && r.status === "completed" && r.done >= position);
  test.skip(!suite, "Requires the included practice runs");
  const id = suite!.id;
  const root = `/api/runs/${id}/rounds/${position}`;
  return { id, url: `/#learning/${id}/${position}`, root, trace: await get<Replay>(request, root) };
}

async function open(page: Page, root: string, calls: string[]) {
  const trigger = page.getByRole("button", { name: "Trace feedback" });
  await expect(trigger).toHaveCount(1);
  expect(calls).toEqual([]);
  const reply = page.waitForResponse(r => new URL(r.url()).pathname === root + "/feedback");
  await trigger.press("Enter");
  const data: Feedback = await (await reply).json();
  const panel = page.getByRole("dialog", { name: "Trace feedback" });
  const slider = panel.getByRole("slider", { name: "Feedback checkpoint" });
  await expect(slider).toHaveValue(String(data.round - 1));
  return { data, panel, trigger, slider };
}

const percent = (value: number, decimals = 1) => (value * 100).toFixed(decimals) + "%";
type Point = Feedback["checkpoints"][number];
async function checkPick(panel: Locator, data: Feedback, trace: Replay, point: Point, removed?: Point["omissions"][number]) {
  const pick = removed?.pick ?? point.pick;
  const board = data.boards[pick.id];
  const saved = [trace, trace.control].find(side => side?.choice.id === pick.id);
  await expect(panel.locator(".decision-result")).toContainText(pick.loss.toFixed(4));
  await expect(panel.locator(".mini-grid > span")).toHaveText([...board.grid.join("")].map(c => c === "#" ? "" : c));
  await expect(panel.locator(".decision-reader b")).toHaveText(PEOPLE.map(p => pick.expected[p].toFixed(2)));
  await expect(panel.locator(".decision-reader > span:last-child")).toHaveText(
    PEOPLE.map(p => saved ? String(saved.metrics.solved[p]) : "—"));
  if (!saved) await expect(panel.locator(".decision-diff")).toContainText("No saved scores");
  await expect(panel.locator(".feedback-rate > b")).toHaveText(CELLS.map(cell => {
    const [hits, misses] = point.state.counts[cell];
    return percent(cell === removed?.cell ? removed.rate : hits / (hits + misses));
  }));
  await expect(panel.locator(".omitted-point")).toHaveCount(removed ? 1 : 0);
}

test("feedback loads only on request and every checkpoint preserves the sample and exact saved scores", async ({ page, request, calls }) => {
  const { id, url, trace, root } = await practice(request, "full", 5);
  await page.goto("/#learning/" + id + "/1");
  await expect(page.locator(".decision-entry")).toBeVisible();
  await expect(page.getByRole("button", { name: "Trace feedback" })).toHaveCount(0);
  await page.goto("/#replay/" + id + "/5");
  await expect(page.getByRole("button", { name: "Try the rates" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Trace feedback" })).toHaveCount(0);
  await page.goto(url);
  const { data, trigger, panel, slider } = await open(page, root, calls);
  expect(data.sample_digest).toBe(trace.choice.sample_digest);
  expect(data.date).toBe(trace.date);
  expect(data.checkpoints[0].pick.id).toBe(trace.control!.choice.id);
  expect(data.checkpoints.at(-1)!.pick.id).toBe(trace.choice.id);
  const json = panel.getByRole("link", { name: "Feedback JSON" });
  await expect(json).toHaveAttribute("href", root + "/feedback.json");
  await expect(json).toHaveAttribute("download");
  expect(await get<Feedback>(request, root + "/feedback.json")).toEqual(data);
  await expect(slider).toHaveAttribute("min", "0");
  await expect(slider).toHaveAttribute("max", String(trace.round - 1));
  await expect(panel.locator(".feedback-rate svg")).toHaveCount(CELLS.length);
  for (const [i, point] of data.checkpoints.entries()) {
    await slider.press(i === 0 ? "Home" : "ArrowRight");
    await expect(slider).toBeFocused();
    await expect(slider).toHaveValue(String(i));
    await checkPick(panel, data, trace, point);
    await expect(panel.locator(".feedback-matrix button")).toHaveCount(point.attempts.length);
    await expect(panel.locator(".feedback-matrix .skipped")).toHaveCount(point.skipped);
    if (!i) await expect(panel.locator(".feedback-summary")).toContainText("no reader feedback");
  }
  await panel.getByText("See all eight clues", { exact: true }).click();
  await expect(panel.locator(".decision-words li b")).toHaveText(trace.choice.words.map(w => w.answer));
  const a11y = await new AxeBuilder({ page }).include("dialog[open]")
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(a11y.violations.map(v => [v.id, v.nodes[0].failureSummary])).toEqual([]);
  await page.keyboard.press("Escape");
  await expect(trigger).toBeFocused();

  // The existing rate switches share the board rendering and remain independently usable.
  const rates = page.waitForResponse(r => new URL(r.url()).pathname === root + "/rates");
  await page.getByRole("button", { name: "Try the rates" }).click();
  const settings: Decision = await (await rates).json();
  await page.getByRole("button", { name: "Initial", exact: true }).click();
  await expect(page.locator(".decision .mini-grid")).toHaveText(settings.boards[settings.picks[0].id].grid.join("").replaceAll("#", ""));
  expect(calls).toEqual([root + "/feedback"]);
});

test("each kind of prior hit and miss can be omitted alone and restored without a new play", async ({ page, request, calls }) => {
  const { url, trace, root } = await practice(request, "full", 4);
  await page.goto(url);
  const { data, panel, slider } = await open(page, root, calls);
  const point = data.checkpoints.at(-1)!;
  const total = data.checkpoints.reduce((sum, c) => sum + c.attempts.length, 0);
  const changed = point.omissions.reduce((sum, o) => sum + (o.pick.id === point.pick.id ? 0 : o.count), 0);
  await expect(panel.locator(".feedback-summary")).toContainText(`${changed} of ${total} cases`);
  const detail = panel.getByRole("region", { name: "Selected attempt" });
  for (const omission of point.omissions) {
    const matches = (a: Point["attempts"][number]) => a.cell === omission.cell && a.hit === omission.hit;
    const k = data.checkpoints.findIndex(p => p.attempts.some(matches));
    const turn = data.checkpoints[k].attempts.find(matches)!;
    await panel.getByRole("group", { name: "Attempt round" }).getByRole("button").nth(k - 1).click();
    const move = panel.locator(`[data-move="${PEOPLE.indexOf(turn.persona)}-${turn.step}"]`);
    await move.click();
    await expect(move).toHaveAttribute("aria-pressed", "true");
    await expect(detail).toContainText(turn.clue);
    await expect(detail.locator(".feedback-answer b")).toHaveText([turn.guess || "Blank", turn.answer]);
    await expect(detail.locator(".feedback-impact strong")).toHaveText(percent(omission.rate, 2));
    const kind = turn.hit ? "hit" : "miss";
    await detail.getByRole("button", { name: "Omit this " + kind }).press("Enter");
    await checkPick(panel, data, trace, point, omission);
    await detail.getByRole("button", { name: "Restore " + kind }).press("Enter");
    await checkPick(panel, data, trace, point);
  }
  if (changed) {
    const examples = point.omissions.filter(o => o.pick.id !== point.pick.id);
    for (const [i, item] of examples.entries()) {
      await panel.getByRole("button", { name: i === 0 ? "Try an example" : "Next example" }).click();
      await expect(panel.locator(".decision-diff")).toContainText("Omission changes the choice.");
      await checkPick(panel, data, trace, point, item);
    }
    await slider.press("ArrowLeft");
    await checkPick(panel, data, trace, data.checkpoints.at(-2)!);
  }
  expect(calls).toEqual([root + "/feedback"]);
});

test("skipped slots cannot be omitted and replay opens the exact earlier reader and step", async ({ page, request, calls }) => {
  const { id, url, root } = await practice(request, "10", 25);
  await page.goto(url);
  const { data, panel } = await open(page, root, calls);
  const round = data.checkpoints.findIndex(p => p.skipped);
  expect(round).toBeGreaterThan(0);
  const point = data.checkpoints[round];
  await panel.getByRole("group", { name: "Attempt round" }).getByRole("button").nth(round - 1).press("Enter");
  const matrix = panel.locator(".feedback-matrix");
  await expect(matrix.locator(".skipped")).toHaveCount(point.skipped);
  await expect(matrix.getByRole("button")).toHaveCount(24 - point.skipped);
  const reader = PEOPLE.find(p => point.attempts.filter(a => a.persona === p).length < 8)!;
  const attempts = point.attempts.filter(a => a.persona === reader);
  const turn = attempts.at(-1)!;
  const row = PEOPLE.indexOf(reader);
  await matrix.locator(`[data-move="${row}-1"]`).press("End");
  const last = matrix.locator(`[data-move="${row}-${turn.step}"]`);
  await expect(last).toBeFocused();
  await expect(last).toHaveAttribute("aria-pressed", "true");
  await last.press("ArrowLeft");
  await page.keyboard.press("ArrowRight");
  await expect(last).toBeFocused();
  const link = panel.getByRole("link", { name: "Replay attempt" });
  const base = `#replay/${id}/${point.position}`;
  const attempt = base + "/" + reader + "/";
  await expect(link).toHaveAttribute("href", attempt + turn.step);
  await link.press("Enter");
  await expect(panel).toHaveCount(0);
  await expect(page.locator(".reader-tabs ." + reader + "[aria-pressed=true]")).toHaveCount(1);
  const current = page.getByRole("region", { name: "Current attempt" });
  await expect(current).toContainText("Attempt " + turn.step + " of " + attempts.length);
  await expect(current).toContainText(turn.clue);
  await page.goto("/" + attempt + "8");
  await expect(current).toContainText("Attempt " + attempts.length + " of " + attempts.length);
  await page.goto("/" + attempt + "0");
  await expect(current).toContainText("Attempt " + Math.min(5, attempts.length) + " of ");
  await page.goto("/" + attempt + "2");
  await expect(current).toContainText("Attempt 2 of ");
  await page.getByRole("group", { name: "Creator version" }).getByRole("button", { name: "Control" }).click();
  await expect(page).toHaveURL(u => u.hash === base + "/control/" + reader + "/2");
  await expect(current).toContainText("Attempt 2 of ");
  expect(calls).toEqual([root + "/feedback"]);
});
