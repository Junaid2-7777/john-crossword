import { expect, test } from "@playwright/test";

test("only the matching recorded archive can link a benchmark to its exact replay", async ({ page, request, baseURL }) => {
  test.setTimeout(90_000);
  const errors: string[] = [];
  page.on("pageerror", e => errors.push(String(e)));
  page.on("request", r => { if (new URL(r.url()).origin !== new URL(baseURL!).origin) errors.push(r.url()); });
  const response = await request.get("/api/benchmarks");
  expect(response.ok()).toBeTruthy();
  const data: { items: { id: string; origin?: string; journal_id?: string }[] } = await response.json();
  const id = (origin: string) => data.items.find(item =>
    item.origin === origin && item.journal_id === "practice-full-10000")!.id;
  const position = 49999;
  const mark = "#replay/ref-practice-full-10000/" + position;
  const panel = page.getByRole("dialog", { name: "Benchmark log" });
  await page.goto("/");
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Runs", exact: true }).click();
  await page.getByRole("button", { name: "Benchmark log" }).click();
  for (const origin of ["baseline", "registered"]) {
    await panel.getByRole("searchbox").fill(id(origin));
    await panel.getByRole("button", { name: /10,000 trials · all news/ }).click();
    await panel.getByRole("spinbutton", { name: "Jump to puzzle" }).fill(String(position));
    await panel.getByRole("button", { name: "Go", exact: true }).click();
    const row = panel.locator(".archive-scores details").filter({ hasText: "#49,999" });
    await row.locator("summary").click();
    await expect(row.getByText("Choice prefix")).toBeVisible();
    if (origin === "baseline") {
      await expect(row.getByRole("link")).toHaveCount(0);
      await panel.getByRole("button", { name: "Back to runs" }).click();
    } else {
      await expect(row.getByRole("link", { name: "Replay learning" })).toHaveAttribute("href", mark);
      const control = row.getByRole("link", { name: "Replay fixed" });
      await expect(control).toHaveAttribute("href", mark + "/control");
      await control.click();
      await expect(panel).not.toBeVisible();
      expect(new URL(page.url()).hash).toBe(mark + "/control");
      await expect(page.locator(".board").first()).toBeVisible({ timeout: 30_000 });
    }
  }
  expect(errors).toEqual([]);
});

test("each published formal run links all its logged choices to the correct replay", async ({ page, request }) => {
  type Entry = { id: string; first: number; origin?: string; journal_id?: string; through: number };
  type Experiment = { id: string; kind: string; total: number };
  const data: { items: Entry[] } = await (await request.get("/api/benchmarks")).json();
  const results: { experiments: Experiment[] } = await (await request.get("/api/results")).json();
  const formal = results.experiments.filter(r => ["training", "audit", "finals"].includes(r.kind));
  test.skip(!formal.length, "This checkout only has practice results.");
  await page.goto("/#runs");
  await page.getByRole("button", { name: "Benchmark log" }).click();
  const panel = page.getByRole("dialog", { name: "Benchmark log" });
  for (const exp of formal) {
    const matches = data.items.filter(r =>
      r.origin === "registered" && r.journal_id === "official-" + exp.kind);
    expect(matches).toHaveLength(1);
    const [entry] = matches;
    expect(entry.through).toBe(exp.total);
    await panel.getByRole("searchbox").fill(entry.id);
    await panel.locator(`#logged-${entry.first}`).click();
    const rows = panel.locator(".archive-scores details");
    await expect(rows).toHaveCount(exp.total);
    for (let i = 0; i < exp.total; i++) {
      const row = rows.nth(i);
      await row.locator("summary").click();
      const url = `#replay/${exp.id}/${i + 1}`;
      await expect(row.getByRole("link", { name: exp.kind === "finals" ? "Replay puzzle" : "Replay learning" }))
        .toHaveAttribute("href", url);
      const fixed = row.getByRole("link", { name: "Replay fixed" });
      if (exp.kind === "finals") await expect(fixed).toHaveCount(0);
      else await expect(fixed).toHaveAttribute("href", url + "/control");
    }
    await panel.getByRole("button", { name: "Back to runs" }).click();
  }
});
