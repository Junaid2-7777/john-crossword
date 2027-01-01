import { expect, test } from "@playwright/test";
import type { ChallengeResult } from "../components/challenge";
import type { Overview } from "../components/results";
import type { Result } from "../lib/model";

test("Play hides scores and accepts each published reader's exact attempts through the last miss", async ({ page, request }) => {
  test.setTimeout(120_000);
  const results: Overview = await (await request.get("/api/results")).json();
  const run = results.experiments.find(e => e.kind === "finals") ??
    results.experiments.find(e => e.kind === "training");
  test.skip(!run, "Requires a published puzzle");
  const game = run!;
  const leaks: string[] = [];
  page.on("request", req => {
    if (/^\/api\/runs\/[^/]+\/(rounds\/|report)/.test(new URL(req.url()).pathname)) leaks.push(req.url());
  });
  const button = (name: string) => page.getByRole("button", { name, exact: true });
  for (const row of game.rows) {
    await test.step(row.date, async () => {
      // Read the public trace with a separate test client. The page itself gets only the mask and clues.
      const path = game.id + "/" + row.position;
      const wire: Result["puzzle"] = await (await request.get("/api/runs/" + game.id +
        "/rounds/" + row.position + "/puzzle.json")).json();
      await page.goto("/#play/" + path);
      await page.locator(".choose").click();
      const choices = page.locator(".picker-row");
      await expect(choices).toHaveCount(game.rows.length);
      await expect(choices.locator(".triplet")).toHaveCount(0);
      await choices.nth(row.position - 1).click();
      await expect(page.locator(".board .letter")).toHaveCount(0);
      await button("Reader challenge").click();
      for (const [index, recorded] of wire.plays.entries()) {
        const submit = async (click: () => Promise<void>) => {
          const [response] = await Promise.all([page.waitForResponse(r =>
            r.url().endsWith("/api/play/" + path + "/challenge")), click()]);
          expect(response.status()).toBe(200);
          return await response.json() as ChallengeResult;
        };
        if (index) await button("Change reader").click();
        const initial = await submit(() => page.locator(".challenge-choices button." + recorded.persona).click());
        expect(initial.attempts).toHaveLength(0);
        expect(initial.comparison).toBeNull();
        for (const [i, turn] of recorded.attempts.entries()) {
          await page.locator(".challenge-clues .clue-row")
            .filter({ has: page.getByText(turn.word, { exact: true }) }).click();
          if (turn.guess) await page.getByRole("textbox", { name: /Your guess/ }).fill(turn.guess);
          else await button("Blank").click();
          const result = await submit(() => button(turn.guess ? "Submit" : "Count a miss").click());
          const last = i === recorded.attempts.length - 1;
          expect(result.complete).toBe(last);
          expect(result.attempts.map(({ word, guess }) => ({ word, guess }))).toEqual(recorded.attempts.slice(0, i + 1));
          if (!last) expect(result.comparison).toBeNull();
          else {
            const own = { attempts: result.attempts, solved: result.solved, gave_up: result.gave_up };
            expect(own.solved).toBe(recorded.words_solved);
            expect(own.gave_up).toBe(recorded.gave_up);
            expect(result.comparison).toEqual(own);
          }
        }
        await expect(page.getByRole("heading", { name: "Challenge complete" })).toBeVisible();
      }
    });
  }
  expect(leaks).toEqual([]);
});
