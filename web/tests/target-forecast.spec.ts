import AxeBuilder from "@axe-core/playwright";
import { expect, test as base, type APIRequestContext, type Locator } from "@playwright/test";
import type { Experiment, Overview } from "../components/results";
import type { TargetReport } from "../components/target-forecast";
import { PEOPLE, type Replay } from "../lib/model";

const test = base.extend<{ readOnly: void }>({
  readOnly: [async ({ context, baseURL }, run) => {
    const origin = new URL(baseURL!).origin;
    const issues: string[] = [];
    context.on("weberror", event => issues.push(event.error().message));
    context.on("console", event => {
      if (event.type() === "error" || /hydrat|server[- ]render|useLayoutEffect/i.test(event.text())) issues.push(event.text());
    });
    await context.route("**/*", route => {
      const req = route.request();
      if (new URL(req.url()).origin === origin && ["GET", "HEAD"].includes(req.method())) return route.continue();
      issues.push("Blocked " + req.method() + " " + req.url());
      return route.abort();
    });
    await context.routeWebSocket(/.*/, socket => { issues.push(socket.url()); return socket.close(); });
    await run();
    expect(issues).toEqual([]);
  }, { auto: true }],
});

async function read<T>(request: APIRequestContext, path: string): Promise<T> {
  const response = await request.get(path, { maxRedirects: 0 });
  expect(response.status(), path).toBe(200);
  return response.json();
}

const names = { sports_fan: "Sports", entertainment_fan: "Entertainment", current_affairs_fan: "Current affairs" };
const date = (iso: string) => new Intl.DateTimeFormat("en-GB", {
  timeZone: "UTC", day: "numeric", month: "short",
}).format(new Date(iso + "T00:00:00Z"));
const percent = (p: number) => (p * 100).toFixed(2) + "%";
const values = (first: number, second: number, delta = second - first) =>
  [first.toFixed(6), second.toFixed(6), (delta > 0 ? "+" : "") + delta.toFixed(6)];

async function checkHeadlines(panel: Locator, item: Experiment, report: TargetReport) {
  const rows = item.kind === "training" ? item.rows.slice(1) : item.rows;
  const joint = rows.filter(row => row.in_band === PEOPLE.length).length;
  const scores = rows.flatMap(row => PEOPLE.map(who => row.scores[who]));
  const hits = scores.filter(score => score === 5 || score === 6).length;
  const mean = scores.reduce((sum, score) => sum + Math.max(0, 5 - score, score - 6), 0) / scores.length;
  expect(report.all_in_band).toBe(joint);
  expect(report.in_band).toBe(hits);
  expect(report.mean_distance).toBeCloseTo(mean, 9);
  expect(report.plays).toBe(scores.length);
  expect(report.dates.map(d => [d.position, d.date])).toEqual(rows.map(row => [row.position, row.date]));
  if (item.kind === "finals") {
    expect(rows).toHaveLength(3);
    await expect(panel.locator(".target-finals dd")).toHaveText(
      [joint + " / 3 puzzles", hits + " / 9 plays", mean.toFixed(3) + " words"]);
    await expect(panel).toContainText("no final control puzzles");
    return;
  }
  const controls = rows.map(row => PEOPLE.map(who => row.control_scores![who]));
  const fixedJoint = controls.filter(scores => scores.every(score => score === 5 || score === 6)).length;
  const fixedHits = controls.flat().filter(score => score === 5 || score === 6).length;
  const fixedMean = controls.flat().reduce((sum, score) => sum + Math.max(0, 5 - score, score - 6), 0) / scores.length;
  const grid = panel.locator(".target-choices");
  await expect(grid.locator("thead th").last()).toHaveText("Fixed control");
  await expect(grid.locator("td")).toHaveText([
    joint + " / " + rows.length, fixedJoint + " / " + rows.length,
    hits + " / " + scores.length, fixedHits + " / " + scores.length,
    mean.toFixed(3), fixedMean.toFixed(3),
  ]);
  if (item.kind === "training") expect([joint, fixedJoint, rows.length]).toEqual([0, 1, 4]);
}

const sections = { training: "Training", audit: "Follow-up", finals: "Final puzzles" };
for (const kind of ["training", "audit", "finals"] as const) {
  test(sections[kind] + " · joint results and both target forecasts for every saved reader play", async ({ page, request }) => {
    const overview = await read<Overview>(request, "/api/results");
    const item = overview.experiments.find(e => e.kind === kind);
    test.skip(!item?.receipt && !item?.target_forecast, "Requires a published " + sections[kind] + " run");
    const report = item!.target_forecast!;
    expect(report).toBeDefined();
    await page.goto("/");
    await page.getByRole("button", { name: "Study results", exact: true }).click();
    const sheet = page.getByRole("dialog", { name: "Study results" });
    const panel = sheet.getByRole("region", { name: sections[kind], exact: true });
    await checkHeadlines(panel, item!, report);

    const scope = panel.locator(".target-check");
    const summary = scope.locator("summary");
    await expect(summary).toContainText(report.delta < 0 ? "error fell" : report.delta > 0 ? "error rose" : "Same mean error");
    await expect(scope.locator(".target-plot")).toBeHidden();
    await summary.press("Enter");
    const dates = scope.getByRole("group", { name: "Select a forecast date" }).getByRole("button");
    const errors = scope.getByRole("table", { name: "Squared error for solving 5 or 6" }).locator("tbody tr");
    await expect(dates).toHaveText(report.dates.map(d => date(d.date)));
    const link = scope.getByRole("link", { name: /^Replay/ });
    let firstTotal = 0, secondTotal = 0;
    for (const [i, day] of report.dates.entries()) {
      const replay = await read<Replay>(request, "/api/runs/" + item!.id + "/rounds/" + day.position);
      await dates.nth(i).press("Space");
      await expect(dates.nth(i)).toHaveAttribute("aria-pressed", "true");
      const buttons = scope.getByRole("group", { name: "Reader forecasts for " + date(day.date) + " " + day.date.slice(0, 4) }).getByRole("button");
      await expect(buttons).toHaveCount(3);
      let first = 0, second = 0;
      for (const [j, who] of PEOPLE.entries()) {
        const play = day.readers[who];
        expect(play.attempts).toBe(replay.audits[who].attempts.length);
        expect(play.solved).toBe(replay.metrics.solved[who]);
        expect(play.outcome).toBe(Number([5, 6].includes(play.solved)));
        expect(play.initial).toBeCloseTo(replay.choice.frozen_forecast[who].in_band_probability, 6);
        expect(play.updated).toBeCloseTo(replay.choice.forecast[who].in_band_probability, 6);
        const a = (play.initial - play.outcome) ** 2, b = (play.updated - play.outcome) ** 2;
        first += a;
        second += b;
        const row = buttons.nth(j);
        await row.press("Enter");
        await expect(row).toBeFocused();
        await expect(row).toHaveAttribute("aria-pressed", "true");
        await expect(row).toHaveAccessibleName(new RegExp("^" + names[who]));
        await expect(row).toContainText(percent(play.initial));
        await expect(row).toContainText(percent(play.updated));
        for (const key of ["initial", "updated"] as const) {
          const left = await row.locator(".target-track .target-" + key).evaluate(el => parseFloat((el as HTMLElement).style.left));
          expect(left).toBeCloseTo(play[key] * 100, 3);
        }
        await expect(scope.getByRole("status")).toContainText(play.solved + " solved in " + play.attempts + " attempts");
        await expect(scope.getByRole("status")).toContainText(play.outcome ? "In range (1)" : "Outside range (0)");
        await expect(link).toHaveAttribute("href", "#replay/" + item!.id + "/" + day.position + "/" + who + "/" + play.attempts);
        await expect(errors.nth(2).locator("td")).toHaveText(values(a, b));
      }
      expect(day.initial_error).toBeCloseTo(first / PEOPLE.length, 9);
      expect(day.updated_error).toBeCloseTo(second / PEOPLE.length, 9);
      await expect(errors.nth(1).locator("td")).toHaveText(values(day.initial_error, day.updated_error, day.delta));
      firstTotal += first;
      secondTotal += second;
    }
    expect(report.initial_error).toBeCloseTo(firstTotal / report.plays, 9);
    expect(report.updated_error).toBeCloseTo(secondTotal / report.plays, 9);
    expect(report.delta).toBeCloseTo((secondTotal - firstTotal) / report.plays, 9);
    await expect(errors.first().locator("td")).toHaveText(values(report.initial_error, report.updated_error, report.delta));
    // Only the body of the drawer should scroll. Its title and Close button stay reachable.
    expect(await sheet.evaluate(el => el.scrollHeight - el.clientHeight)).toBeLessThanOrEqual(1);
    await expect(sheet.getByRole("button", { name: "Close", exact: true })).toBeInViewport();
    const axe = await new AxeBuilder({ page }).include("dialog[open]")
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
    expect(axe.violations.map(v => [v.id, v.nodes[0].failureSummary])).toEqual([]);
    const expected = await link.getAttribute("href");
    await link.press("Enter");
    await expect(sheet).toHaveCount(0);
    expect(new URL(page.url()).hash).toBe(expected);
    await expect(page.getByRole("heading", { name: "Current affairs attempts" })).toBeVisible();
    const last = report.dates.at(-1)!;
    await expect(page.getByRole("slider", { name: "Replay position" })).toHaveValue(String(last.readers.current_affairs_fan.attempts));
  });
}
