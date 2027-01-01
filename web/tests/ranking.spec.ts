import AxeBuilder from "@axe-core/playwright";
import { expect, test as base, type APIRequestContext, type Locator, type Page } from "@playwright/test";
import type { MatchExplanation } from "../components/ranking";
import type { Boot, Person, Replay } from "../lib/model";

const test = base.extend<{ calls: string[] }>({
  calls: async ({ context, baseURL }, run) => {
    const origin = new URL(baseURL!).origin;
    const calls: string[] = [], issues: string[] = [];
    context.on("weberror", event => issues.push(event.error().message));
    context.on("console", event => {
      if (event.type() === "error" || /hydrat|server[- ]render|useLayoutEffect/i.test(event.text())) issues.push(event.text());
    });
    await context.route("**/*", route => {
      const req = route.request(), url = new URL(req.url());
      if (url.origin === origin && ["GET", "HEAD"].includes(req.method())) {
        if (url.pathname.includes("/ranking/") || url.pathname.startsWith("/api/news/")) calls.push(url.pathname);
        return route.continue();
      }
      issues.push("Blocked " + req.method() + " " + req.url());
      return route.abort();
    });
    await context.routeWebSocket(/.*/, socket => { issues.push(socket.url()); return socket.close(); });
    await run(calls);
    expect(issues).toEqual([]);
  },
});

async function get<T>(request: APIRequestContext, path: string): Promise<T> {
  const response = await request.get(path, { maxRedirects: 0 });
  expect(response.status(), path).toBe(200);
  return response.json();
}

async function training(page: Page, request: APIRequestContext, calls: string[],
  who: Person, round: number, step: number, control = false) {
  const { runs, rules } = await get<Boot>(request, "/api/bootstrap");
  const run = runs.find(r => r.source === "reference" && r.id === "ref-training" && r.done >= round);
  test.skip(!run, "Requires the published training replay");
  const root = "/api/runs/ref-training/rounds/" + round;
  const replay = await get<Replay>(request, root);
  const result = control ? replay.control! : replay;
  const move = result.audits[who].attempts[step - 1];
  const word = result.choice.words.find(w => w.id === move.word)!;
  const path = (person: Person) => root + (control ? "/control" : "") + "/ranking/" + person + "/" + word.id;
  await page.goto("/#replay/ref-training/" + round + (control ? "/control" : "") + "/" + who + "/" + step);
  await page.getByRole("button", { name: "Inspect guess", exact: true }).click();
  const panel = page.getByRole("dialog", { name: /Decision record/ });
  const trigger = panel.getByRole("button", { name: "Explain match" });
  await expect(panel).toContainText(word.clue);
  await expect(panel).toContainText(move.reason);
  await expect(trigger).toHaveAttribute("aria-expanded", "false");
  await expect(panel.locator(".match-details")).toHaveCount(0);
  expect(calls).toEqual([]);

  async function explain(person: Person, button = trigger) {
    const reply = page.waitForResponse(r => new URL(r.url()).pathname === path(person));
    await button.press("Enter");
    const data: MatchExplanation = await (await reply).json();
    await expect(panel.locator(".match-details")).toBeVisible();
    await expect(trigger).toHaveAttribute("aria-expanded", "true");
    expect(calls.at(-1)).toBe(path(person));
    expect(data.slot).toBe(move.word);
    expect(data.reader).toBe(person);
    expect(data.pattern).toBe(result.audits[person].attempts.find(m => m.word === word.id)!.pattern);
    expect(data.view_hash).toBe(result.audits[person].view_hash);
    return data;
  }
  return { rules, move, word, panel, path, trigger, explain };
}

type Match = MatchExplanation["candidates"][number];
async function selected(panel: Locator, item: Match) {
  const { coverage, proximity, headline, capital } = item.contributions;
  expect(coverage + proximity + headline + capital).toBeCloseTo(item.score, 8);
  await expect(panel.locator(".match-selector h4")).toContainText(item.word);
  await expect(panel.locator(".match-selector h4 span")).toHaveText("Rank " + item.rank + " before crossings");
  await expect(panel.locator(".match-equation dd")).toHaveText(
    [coverage, proximity, headline, capital, item.score].map(x => x.toFixed(6)));
  expect(await panel.locator(".match-passage blockquote").textContent()).toBe(item.excerpt);
  const shared = await panel.locator(".match-terms .matched th").allTextContents();
  const nearby = await panel.locator(".match-terms tbody tr:has(td:nth-child(5) .right) th").allTextContents();
  expect(shared.sort()).toEqual([...item.shared].sort());
  expect(nearby.sort()).toEqual([...item.nearby].sort());
}

async function openPassage(page: Page, panel: Locator, item: Match, day: string, calls: string[]) {
  const open = panel.getByRole("button", { name: "Open match in News" });
  await open.press("Enter");
  const news = page.getByRole("dialog", { name: /^Article/ });
  const highlight = news.locator("[data-source-range]");
  await expect(highlight).toBeInViewport();
  expect(await highlight.textContent()).toBe(item.excerpt);
  await expect(news.getByRole("heading", { name: item.title, exact: true })).toBeVisible();
  expect(calls.at(-1)).toBe("/api/news/" + day + "/" + item.sources[0].id);
  await page.keyboard.press("Escape");
  await expect(open).toBeFocused();
  await selected(panel, item);
}

test("ranked matches explain a blank, a stronger excluded word and the full-text reader’s selection", async ({ page, request, calls }) => {
  const { panel, move, word, rules, path, trigger, explain } = await training(page, request, calls, "sports_fan", 2, 6);
  expect(move.guess).toBe("");
  expect(move.score).toBeLessThan(rules.reader.minimum_score);
  await expect(trigger).toBeInViewport();
  const data = await explain("sports_fan");
  const [top, other, sentence] = data.candidates;
  const [rejected] = data.excluded;
  const slider = panel.getByRole("slider", { name: "Inspect a match" });
  expect(calls).toEqual([path("sports_fan")]);
  expect(top.word).toBe(word.answer);
  expect(top.score).toBeCloseTo(move.score, 6);
  expect(top.sources[0].id).not.toBe(word.article_id);
  await expect(panel.locator(".match-passage")).toContainText("Different article from the clue");
  await expect(panel.locator(".rank-limits b")).toHaveText([
    rules.reader.minimum_score.toFixed(3), rules.reader.minimum_lead.toFixed(3),
  ]);
  await expect(panel.locator(".ranks .track i")).toHaveCount(data.candidates.length);
  await expect(panel.locator(".match-section")).toContainText(move.margin.toFixed(3) + " apart");
  await expect(panel.locator(".match-crossings")).toContainText(data.compatible + " of " + data.ranked);
  const terms = [...data.terms].sort((a, b) => b.weight - a.weight);
  const rows = panel.locator(".match-terms tbody tr");
  await expect(rows.locator("th")).toHaveText(terms.map(t => t.term));
  await expect(rows.locator("td:nth-child(2)")).toHaveText(terms.map(t => t.frequency.toLocaleString("en-US")));
  await expect(rows.locator(".term-weight")).toHaveText(terms.map(t => t.weight.toFixed(3)));
  await selected(panel, top);
  await openPassage(page, panel, top, data.day, calls);
  await panel.locator(".ranks button").nth(1).click();
  await selected(panel, other);
  await slider.press("ArrowRight");
  await expect(slider).toBeFocused();
  expect(sentence.field).toBe("body");
  await selected(panel, sentence);
  await openPassage(page, panel, sentence, data.day, calls);
  await expect(slider).toHaveValue("3");

  expect(rejected.score).toBeGreaterThan(top.score);
  await panel.getByRole("button", { name: new RegExp("^" + rejected.word) }).click();
  await selected(panel, rejected);
  for (const i of rejected.conflicts) await expect(panel.locator(".match-conflict")).toContainText(
    "Position " + i + " needs " + move.pattern[i - 1] + ", got " + rejected.word[i - 1]);
  await openPassage(page, panel, rejected, data.day, calls);
  await slider.press("End");
  await selected(panel, data.excluded.at(-1)!);
  expect(calls.filter(p => p.includes("/ranking/"))).toEqual([path("sports_fan")]);
  const full = await explain("current_affairs_fan", panel.getByRole("button", { name: /^Current affairs,/ }));
  expect(full.candidates[0].sources[0].id).toBe(word.article_id);
  await expect(slider).toHaveValue("1");
  await selected(panel, full.candidates[0]);
  await expect(panel.locator(".match-passage")).toContainText("Same article as the clue");
  await panel.getByText("How the reader scored each word", { exact: true }).click();
  const audit = await new AxeBuilder({ page }).include("dialog[open]")
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(audit.violations.map(v => [v.id, v.nodes[0].failureSummary])).toEqual([]);
  await trigger.click();
  await expect(trigger).toHaveAttribute("aria-expanded", "false");
  await panel.getByRole("button", { name: /^Entertainment,/ }).click();
  await expect(panel.locator(".match-details")).toHaveCount(0);
  expect(calls.filter(p => p.includes("/ranking/"))).toEqual([path("sports_fan"), path("current_affairs_fan")]);
});

test("control explanations use the control puzzle and retain its confirmed-letter rules", async ({ page, request, calls }) => {
  const { panel, move, path, explain } = await training(page, request, calls, "sports_fan", 2, 1, true);
  const data = await explain("sports_fan");
  expect(calls).toEqual([path("sports_fan")]);
  expect(data.candidates[0].word).toBe(move.guess);
  await selected(panel, data.candidates[0]);
  await expect(panel.locator(".match-section")).toContainText("two matching clue terms");
  await expect(panel.locator(".match-removed")).toHaveCount(0);
  await panel.getByRole("button", { name: "Next match" }).click();
  await selected(panel, data.candidates[1]);
  await panel.getByRole("button", { name: "Previous match" }).click();
  await selected(panel, data.candidates[0]);
});

test("crossings can remove every candidate, or there may be no matching text at all", async ({ page, request, calls }) => {
  const crossed = await training(page, request, calls, "sports_fan", 2, 7);
  const data = await crossed.explain("sports_fan");
  expect(data.compatible).toBe(0);
  expect(data.excluded.length).toBeGreaterThan(1);
  await selected(crossed.panel, data.excluded[0]);
  await crossed.panel.getByRole("slider", { name: "Inspect a match" }).press("End");
  await selected(crossed.panel, data.excluded.at(-1)!);
  await expect(crossed.panel.locator(".match-conflict")).toBeVisible();
  await page.keyboard.press("Escape");
  calls.length = 0;
  const empty = await training(page, request, calls, "entertainment_fan", 5, 5);
  const none = await empty.explain("entertainment_fan");
  expect(none.ranked).toBe(0);
  await expect(empty.panel.locator(".match-crossings, .match-equation, .match-passage")).toHaveCount(0);
  await expect(empty.panel.locator(".match-details")).toContainText("No words of this length matched");
  await expect(empty.panel.locator(".match-terms tbody th")).toHaveCount(none.terms.length);
});

test("indistinguishable passages keep both source links and no single attribution", async ({ page, request, calls }) => {
  const { panel, word, path, explain } = await training(page, request, calls, "sports_fan", 2, 6);
  const endpoint = path("sports_fan");
  // The published five-day sample has no duplicate passages. Simulate the same
  // headline appearing on the clue article as well, in this response only.
  await page.route(endpoint, async route => {
    const response = await route.fetch();
    const data: MatchExplanation = await response.json();
    const sources = data.candidates[0].sources;
    sources.push({ ...sources[0], id: word.article_id });
    calls.push(endpoint);
    await route.fulfill({ response, json: data });
  });
  const { candidates: [top], day } = await explain("sports_fan");
  const passage = panel.locator(".match-passage");
  await expect(passage).toContainText("2 passages match. The original occurrence is uncertain.");
  await expect(passage.getByRole("button", { name: "Open match in News" })).toHaveCount(0);
  await expect(passage.getByRole("button")).toHaveText([
    "Match 1 in News · different article", "Match 2 in News · clue article",
  ]);
  const original = passage.getByRole("button", { name: "Match 1 in News" });
  await original.press("Enter");
  const news = page.getByRole("dialog", { name: /^Article/ });
  await expect(news.locator("[data-source-range]")).toHaveText(top.excerpt);
  expect(calls.at(-1)).toBe("/api/news/" + day + "/" + top.sources[0].id);
  await page.keyboard.press("Escape");
  await expect(original).toBeFocused();
  await selected(panel, top);
});
