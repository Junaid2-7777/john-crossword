import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { expect, test, type APIRequestContext, type Locator, type Page } from "@playwright/test";
import type { Overview } from "../components/results";
import { PEOPLE, type Result } from "../lib/model";

async function published(request: APIRequestContext) {
  const response = await request.get("/api/results");
  expect(response.status()).toBe(200);
  const data: Overview = await response.json();
  const finals = data.experiments.find(e => e.kind === "finals");
  test.skip(!finals && !data.files.includes("submission.zip"), "Requires the released final puzzles");
  expect(finals?.rows).toHaveLength(3);
  expect(finals?.receipt).toMatchObject({ wire_checks: 3, replayed_plays: 9 });
  return { data, finals: finals! };
}

async function openResults(page: Page) {
  await page.getByRole("button", { name: "Study results", exact: true }).click();
  const sheet = page.getByRole("dialog", { name: "Study results" });
  await expect(sheet).toBeVisible();
  return sheet;
}

async function download(page: Page, link: Locator, name: string) {
  const [file] = await Promise.all([page.waitForEvent("download"), link.click()]);
  expect(file.suggestedFilename()).toBe(name);
  const chunks: Buffer[] = [];
  for await (const chunk of await file.createReadStream()) chunks.push(chunk);
  expect(await file.failure()).toBeNull();
  return Buffer.concat(chunks);
}

test("all three final score rows open their own board and replay the submitted guesses", async ({ page, request }) => {
  const { finals } = await published(request);
  await page.goto("/");
  for (const row of finals.rows) {
    const sheet = await openResults(page);
    const panel = sheet.getByRole("region", { name: "Final puzzles" });
    const scores = panel.locator("a.study-line");
    await expect(scores).toHaveCount(3);
    const line = scores.nth(row.position - 1);
    await expect(line).toHaveAttribute("href", `#replay/${finals.id}/${row.position}`);
    await line.press("Enter");
    await expect(sheet).toHaveCount(0);
    await expect(page.getByRole("heading", { name: "Frozen creator" })).toBeVisible();
    await expect(page.getByRole("group", { name: "Creator version" })).toHaveCount(0);
    const link = page.getByRole("link", { name: "Puzzle JSON", exact: true });
    await expect(link).toHaveAttribute("href", `/api/runs/${finals.id}/rounds/${row.position}/puzzle.json`);
    const id = "final-" + row.position;
    const wire: Result["puzzle"] = JSON.parse((await download(page, link, id + ".json")).toString("utf8"));
    expect(wire.news_date).toBe(row.date);
    expect(wire.puzzle_id).toBe(id);
    expect(wire.words).toHaveLength(8);
    expect(wire.plays).toHaveLength(3);
    const readers = page.getByRole("group", { name: "Choose a reader to replay" });
    for (const who of PEOPLE) {
      const play = wire.plays.find(p => p.persona === who)!;
      expect(play.words_solved).toBe(row.scores[who]);
      const reader = readers.locator("button." + who);
      await expect(reader).toContainText(play.words_solved + " / 8");
      await reader.click();
      await expect(reader).toHaveAttribute("aria-pressed", "true");
      const moves = page.locator(".move-row").filter({ hasNot: page.locator(".verdict.skipped") });
      await expect(moves.locator("strong")).toHaveText(play.attempts.map(a => a.word));
      await expect(moves.locator(".move-guess")).toHaveText(play.attempts.map(a => a.guess || "—"));
      await expect(moves.locator(".verdict.right")).toHaveCount(play.words_solved);
    }
    await page.getByRole("button", { name: "Show solution" }).click();
    await expect(page.getByRole("button", { name: "Hide solution" })).toBeVisible();
    const cells = page.locator(".board > *");
    await expect(cells).toHaveCount(81);
    expect(await cells.evaluateAll(items => items.map(item => item.querySelector(".letter")?.textContent || "#")
      .join(""))).toBe(wire.grid.join(""));
  }
  const results = await openResults(page);
  await results.getByRole("link", { name: "Final files and sources" }).click();
  await expect(results).toHaveCount(0);
  const run = page.locator(".run-detail");
  await run.getByText("Export results", { exact: true }).click();
  for (const row of finals.rows) {
    await expect(run.getByRole("link", { name: `final-${row.position}.json`, exact: true }))
      .toHaveAttribute("href", `/api/runs/${finals.id}/rounds/${row.position}/puzzle.json`);
  }
  await run.getByText("Run settings and data", { exact: true }).click();
  for (const row of finals.rows) {
    await expect(run.locator(`a[href^="#news/${finals.id}/"][href$="/${row.date}"]`)
      .filter({ hasText: "Read " })).toBeVisible();
  }
});

// Read the browser's ZIP in memory with the same standard library available to the local server.
// Keep duplicate names in the comparison and never extract attachments onto the user's disk.
function members(bytes: Buffer): string[][] {
  const script = `
import hashlib, io, json, sys, zipfile
with zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read())) as archive:
    pairs = [[f.filename, hashlib.sha256(archive.read(f)).hexdigest()] for f in archive.infolist()]
    print(json.dumps(sorted(pairs)))
`;
  return JSON.parse(execFileSync("python", ["-I", "-S", "-B", "-c", script], { input: bytes, encoding: "utf8" }));
}

const sha = (bytes: Buffer) => createHash("sha256").update(bytes).digest("hex");

test("the five individual downloads match the ZIP, report receipt and puzzle proofs", async ({ page, request }) => {
  const { data, finals } = await published(request);
  test.skip(!data.files.some(f => ["report_receipt.json", "one-page.pdf", "submission.zip"].includes(f)),
    "Requires the published one-page report");
  await page.goto("/");
  const sheet = await openResults(page);
  await sheet.getByRole("button", { name: "Files", exact: true }).click();
  // Keep the six user-facing downloads in Chromium. Read the supporting receipts
  // through their displayed URLs so rapid downloads don't trigger browser throttling.
  const fileLink = (name: string) => sheet.locator(`a[download][href="/api/results/${name}"]`);
  const metadata = async (name: string) => {
    const link = fileLink(name);
    await expect(link).toBeVisible();
    const response = await request.get(await link.getAttribute("href") as string);
    expect(response.status()).toBe(200);
    expect(response.headers()["content-disposition"]).toContain(name);
    return response.json();
  };
  const pdf = await download(page, fileLink("one-page.pdf"), "one-page.pdf");
  const receipt = await metadata("report_receipt.json");
  expect(receipt).toMatchObject({ filename: "one-page.pdf", bytes: pdf.length, sha256: sha(pdf) });
  expect(pdf.toString("latin1")).toContain("/Subject (John Crossword evidence " + receipt.source.digest + ")");
  const decision = await metadata("date_decision.json");
  expect(decision).toMatchObject({ digest: receipt.source.date_decision, send_date: finals.send_date });
  for (const kind of ["training", "audit"]) {
    const saved = await metadata("proof-" + kind + ".json");
    expect(saved.digest).toBe(receipt.source.proofs[kind]);
    expect(saved.digest).toBe(data.experiments.find(e => e.kind === kind)!.receipt!.digest);
  }
  const proof = await metadata("proof-finals.json");
  expect(proof.digest).toBe(receipt.source.proofs.finals);
  expect(proof.digest).toBe(finals.receipt!.digest);
  expect(proof.receipts).toHaveLength(3);
  const log = await download(page, sheet.getByRole("link", { name: /Improvement log/ }), "improvement.md");
  const expected = [["one-page.pdf", sha(pdf)], ["improvement.md", sha(log)]];
  for (const row of finals.rows) {
    const id = "final-" + row.position;
    const name = id + ".json";
    const bytes = await download(page, sheet.getByRole("link", { name: new RegExp("^" + id) }), name);
    expected.push([name, sha(bytes)]);
    // The wire export sorts object keys, and these fields contain only strings, integers and booleans.
    const puzzle: Result["puzzle"] = JSON.parse(bytes.toString("utf8"));
    expect(puzzle).toMatchObject({ puzzle_id: id, news_date: row.date });
    const digest = sha(Buffer.from(JSON.stringify(puzzle)));
    expect(proof.receipts[row.position - 1]).toMatchObject({
      puzzle_id: id, date: row.date, puzzle_digest: digest, plays: 3,
      wire: { status: "PASS", puzzle_id: id, puzzle_digest: digest },
    });
  }
  const zip = await download(page, sheet.getByRole("link", { name: "Download all five files" }), "submission.zip");
  expect(members(zip)).toEqual(expected.sort());
});
