# How John Crossword works

Start with [one local command](../README.md), then follow the question you want to check. The [brief and starter audit](contract.md) separates the supplied checker’s requirements from the extra checks in this repository.

For code changes, see the [developer guide](development.md) for the source map, test commands and release checks.

## Follow one decision

1. **What did each reader know?** Open a replay and inspect a guess. The [topic rules](build/topics.md) determine which articles appear in full. The [player](build/player.md) ranks answers from that reading and can use its own confirmed crossing letters. A separate referee holds the key.
2. **Where did this clue come from?** Open the article from that guess. The [news pipeline](build/news.md) links each candidate to a passage. The [grid search](build/geometry.md) fits eight connected answers without filler. A [daily edition](build/edition.md) binds the puzzle to the chosen reading budget.
3. **What changed after play?** Under Learning, check the hit and miss counts before and after that day. The [selection rule](build/policy.md) calculates the risk of landing outside five or six correct for each reader. In [Try the rates](build/decision.md), turn feedback on and off and see which puzzle wins the same search.
4. **Would you solve it?** [Play or take the reader challenge](build/play.md) with a blank grid and the same reading permissions. Personal guesses stay separate from the creator’s updates.

## Test the learning claim

| Question | Evidence and limits |
| --- | --- |
| Did the required five updates help? | The [training result and worked VOYAGER example](build/training.md) explain the tie on target distance and the gain on individual guess predictions. The [code-written log](../submission/improvement.md) preserves each day. |
| Could the creator predict which readers would solve five or six clues? | The [score forecast check](build/target_forecast.md) independently counts all 256 hit and miss patterns per forecast and compares both sets of probabilities on the same boards. See the [original plan](build/target_plan.md). |
| Does a fifth group of clues help? | [Development and confirmation studies](build/learning_study.md) compare keeping partial hints separate with pooling them. |
| Can one guess change a later choice? | [Trace individual feedback](build/decision.md#trace-one-guess) and check [all 240 omissions](build/feedback_audit.md) against the [advance plan](build/feedback_plan.md). |
| Why stop at five updates? | The brief specifies five. A [ten-day test](build/ten_day.md) compares continuing, freezing, restarting and keeping the initial estimates. |
| Does learning help when the scoring day stays fixed? | The [learning curve](build/sequence_study.md) checks every ordering of five training dates and a separate scoring date, with [the same news and search](build/sequence_plan.md) at zero through five updates. |
| Could the amount of news explain a change? | [Reading study](build/reading_study.md) changes the news on fixed puzzles. [Practice schedules](build/scale.md) also let the creator choose new puzzles. |
| How often do all three readers land in range? | [Three practice runs](build/scale_registered.md) compare 450,000 paired choices over ten distinct dates, including skipped clues and prediction errors. |
| Which readers had a harder puzzle? | [Scores by reader and date](build/breakdown.md) show undershoots, overshoots and how the result changes when one date is omitted from scoring. |
| Could the first clue change the outcome? | [All 40,320 orders](build/order_study.md) give the attainable scores under the original evidence and stopping rules. [Compare each puzzle's most and least favorable orders](build/studies.md#could-the-choice-of-first-clue-reverse-the-result). In Replay, select a score to inspect an order that reaches it. |
| How much can changing one clue matter? | [One-clue replacements](build/variant_study.md) keep the grid, answers, reading set and seven clues fixed. |
| Do better estimates produce better puzzles? | [The studies panel](build/studies.md) separates forecast error on the same attempts from [scores after new selections](build/rate_study.md). The [comparison plan](build/rate_plan.md) sets out all 32 combinations. |
| What happened after five days? | [Training and finals](build/formal.md), the [two-day follow-up](build/followup.md) and [two extra dates](build/transfer.md) serve different purposes. Only five updates enter the final creator. |
| Can the measurements be checked? | [Benchmark history](build/benchmarks.md) covers current and superseded experiments. [Practice storage](build/storage.md) explains what gets saved and [paired trials](build/suite.md) explains which choices share plays. |

## Inspect the editorial work

The [first practice review](build/editorial_review.md), [second edit](build/writer_revision.md), [blind comparison](build/wording_review.md) and [topic audit](build/subject_review.md) document cases where the system struggled. The [final reading procedure](build/playability_plan.md) keeps ratings separate from puzzle selection. The [source comparison](build/source_plan.md) checks whether new dates repeated earlier stories, clues or answers.

The writers cover [explicit relationships](build/patterns.md), [current affairs](build/brieffacts.md), [commerce](build/commerce.md), [roles](build/role_guard.md), [match context](build/sports_context.md), [multi-game scores](build/score_phrases.md) and [venues](build/venues.md). The [article credits](../data/README.md) explain what can be reused and where the originals live.

## Verify a release

- [Local operation and recovery](build/local.md) describes the server, journal and browser state.
- [Collection order](build/release.md) gives the frozen date and fallback rules. [Proof checks](build/proof.md) describe the source, player and output checks. [One-page report](build/report.md) explains how the evidence reaches the PDF.
- [Chronological log](log.md) records development, measured results, abandoned approaches and corrections. The [original design](design.md) and [build plan](build-plan.md) describe the starting point. Historical studies link to their corresponding code revisions.

## Research trail

| Area | Material |
| --- | --- |
| News availability | [Publisher checks and worked clue](research/news.md) · [Scale proposal](research/scale.md) · [Alternate historical archive](build/history.md) · [Early-morning coverage](build/prefix.md) |
| Construction | [Search papers, patents and prior projects](research/construction.md) |
| Reader and editor | [Blind solving, clue rubric and worked example](research/player-and-clues.md) · [Editorial guides, videos and model options](research/practice.md) |
| Learning | [First four-rate proposal and stopping model](research/learning.md) · [Synthetic stress tests](research/stress-test.md) |
