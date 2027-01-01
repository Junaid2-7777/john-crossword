# Paired five-day rehearsals

[The suite](../../engine/suite.py) measures whether the [creator](policy.md) picks
better puzzles after observing play. It accepts prepared [editions](edition.md)
dated **11–20 December 2026** only. It opens no news files and writes no checkpoints.
Every sequence starts at the same five prior count pairs. Keep these measurements
separate from the official learning log.

## Try it offline

Run `python -B -m unittest tests.test_suite` from the repository root. This example
uses the same invented stories as [the tests](../../tests/test_suite.py).

```python
from engine import suite
from tests.test_suite import _first_block

blocks = [_first_block()]
rows = []
report = suite.run(blocks, trials=1, seed=77, sample_size=1, on_pair=rows.append)
print(report["matched"]["delta_histogram"])
```

## If a refreshed search has no grid

The first search on each date must produce a valid pool. If a later seed exhausts the budget with no eligible grid, the two creators use that date's original, validated pool. They still use the scheduled selection seed. The requested grid seed stays in the CSV. The search manifest carries the failed search, source seed and source manifest. The suite reports a nonzero `construction.reused_pools` count and the dashboard flags reuse. Nodes count the unsuccessful search once. The layout and clue totals include the repeated pool. This decision uses only construction feasibility. It occurs before selection or play. Formal runs never refresh their pool.

Each block contains five consecutive editions, earliest first. The zero-based trial
`index` selects `blocks[index % len(blocks)]`. The `round` runs from 1 through 5.
With the [planned blocks](../research/scale.md) of 11–15 and 16–20 December,
500 trials would give 250 sequences per block, 2,500 pairs and ten distinct dates.
Repetition measures variation under sampling. It cannot supply more independent days.

Two decisions introduce variety before play. The first chooses which layouts exist.
After 25 trials per date block the engine builds another pool from the same articles
and the same clue bank. For a zero-based trial and a positive refresh interval the
offset is `trial // (refresh * block_count)`. Add that offset to the original grid
seed. This changes the search order. `--refresh 0` fixes the original pool throughout
and `--refresh 1` rebuilds for each visit to a date. Every run stores the base manifests
and each selection's exact search seed and digest. The journal checks for changes
in the news, clue bank or budget across searches.

The second decision samples from that pool. The default seed is 0 and the default
sample size is 16 layouts. Each round takes
the first 52 bits of SHA-256 over `john-suite-v1:{seed}:{index}:{round}` in UTF-8.
The resulting `selection_seed` fits exactly in a JavaScript number. Supply browser-safe
integers for the original seed and indices too. A sample at least as large as the
pool takes every layout. Both decisions use exactly the same sample before anyone
plays. The control always uses the initial counts. Only the adaptive attempts advance
the counts, including after round five.

## Save, resume and inspect a pair

`on_pair` gets an independent JSON-compatible record after each pair. An exception
stops the run immediately. For a live view, keep a single `suite.SuiteSummary()`,
call `add(row)` on each accepted record and call `report()` to obtain a fresh snapshot.
The accumulator retains counters, exposure identities, input digests and the last
checkpoint. Its ten most frequent items per category update as each row arrives.
A snapshot needs no scan of prior records. `suite.summarize(records)` consumes an
ordered iterable once and returns the same report.

For recovery, save the exact records and the run configuration separately. A JSON
line per record works. Preserve the ordered blocks, code revision, interpreter
version, manifests, seed and sample size. Use one stream per configuration and
news budget.

1. Load complete rows through `summarize`. It accepts any starting trial at round one
   and a partial last trial. It rejects duplicate rounds, gaps, mixed settings,
   inconsistent counts and changed editions within a block.
2. Keep the prefix ending on round five. If a partial trial exists, replay it from
   its first round and compare the regenerated prefix with the saved partial rows.
   Include each row only once. A mismatch calls for checking the inputs.
3. Call `run(blocks, start=next_index, trials=target, ...)` with the original settings.
   Indices run from `start` through `target - 1`. The returned report covers only
   that range. Feed retained and new rows to one accumulator for cumulative totals.
   For example, following seven rows from index 0, retain the first five, restart
   at index 1 and compare the two saved rows before accepting further progress.

To show a saved puzzle, pass the original block index as well as the trial index.

```python
row = rows[1]
detail = suite.reconstruct(
    blocks[row["block"]],
    block_index=row["block"],
    trial=row["index"],
    round_number=row["round"],
    seed=row["seed"],
    sample_size=row["sample_size"],
    offset=row["search"]["offset"],
)
assert detail["record"] == row
```

Reconstruction plays only the necessary prefix. It returns `search_manifest`, `choice`, `puzzle`,
`audits`, `metrics` and a `control` with the same four fields. `state_before`,
`state_after`, `update` and `record` belong to the adaptive round. Use
`isolated=True` to recheck with fresh [reader processes](player.md). Normal development
runs reuse a read-only index per persona and edition. All guesses start from scratch.

## Keys for a results view

| Read from | Meaning |
| --- | --- |
| Row identity | `index`, `block`, `round`, `date`, `seed`, `selection_seed`, `sample_size`, `layout_count`, `combination_count`, `manifest_digest`, `pool_digest`, `sample_digest` |
| Row decisions | `choice_id`, `control_id`, `changed`, `layout_changed`, `answers_added`, `answers_removed`, `clues_changed`, `state_before`, `state_after`, `explanation` |
| Row outcomes | `adaptive` and `control` contain `solved` and `distances` by persona, plus daily metrics. Each side of `exposure` lists answers, article IDs, topic counts, direct clues, stopped personas and forecast stop probabilities |
| Progress | `trials` includes a started trial. `completed_trials` counts fifth updates. `pairs` counts compared rounds. `dates` and `pairs_by_date` show repetition |
| Scope | Top-level `adaptive` and `control` include every round. `matched` includes rounds 2–5. `rounds` has five entries, including empty rounds. Each entry of `blocks` includes its block number, dates, counts, sides and `matched` |
| Paired results | `changed` counts different choices. `layout_changed` counts different grids. `improved`, `tied`, `regressed` and `delta_histogram` compare daily mean distance. `mean_improvement` and `mean_regression` are positive magnitudes within each group |
| Per reader | `personas[persona]` gives both sides' solve distributions, target rates, stop rates and mean stop probabilities, plus that reader's `matched` comparison |
| Variety | `exposure[side]` gives `unique_puzzles`, `repeated_puzzles`, `unique_answers`, `unique_articles`, `topics`, `direct`, `indirect` and `top_puzzles`, `top_answers`, `top_articles`. Tied frequencies retain first appearance |

## Reading the numbers

- **Measure variety two ways.** `unique_answer_sets` ignores order, orientation
  and wording. The puzzle count also distinguishes clue choices and grids.
  `construction` counts the daily pools visited and sums layout and combination
  counts, including items that appear in multiple searches.
- **Distinguish a stop from a skip.** `gave_up` includes reaching the limit on the
  last guess. `early_stops` counts plays where the reader actually left a clue
  untried. `skipped` counts all the entries left out of those plays.

- **Count players once.** Each pair has three `persona_comparisons`. Matching decisions
  require three `actual_plays` and supply three `reused_plays`. Different decisions
  require six executions. Each side's `plays` includes all scored outcomes. Repeated
  trials run the players again. `unique_puzzles.combined` counts distinct date and
  decision ID pairs across both sides. `unique_plays` is three times this count.
- **Compare the same days.** Round one must agree. The primary statistic is
  `matched.mean_distance_delta`, adaptive minus control. Negative favors learning.
  Solving five or six earns distance zero. Four or seven earns one. We classify ties
  from integer totals across the three readers. A different puzzle can tie.
  `loss` adds half the mean daily worst distance to `mean_distance`. Each
  `solved_histogram` has nine counts indexed by solves from 0 through 8.
  `in_band_rate` uses plays and `all_in_band_rate` uses days. Undefined rates are null.
- **Measure forecasts on identical attempts.** A blank is a miss. Skipped slots
  supply no label. `calibration.adaptive` and `calibration.frozen` use the adaptive
  board's attempted slots across all rounds. Both report `brier` as mean squared
  error, weighted by attempts. `matched.brier_delta` compares these two forecasts
  over rounds 2–5. The control board's own Brier score can involve different clues.
  Each `cells` entry and each of ten `bins` gives attempts, hits, mean probability,
  hit rate and Brier score. Bins include the lower bound and exclude the upper bound
  except for the final bin, which includes 1. `expected_calibration_error` averages
  the absolute gap between each bin's mean prediction and hit rate by attempt count.

## Decision log · 1 January 2027 IST

- 05:38. Kept whole trials as the recovery unit. Replaying at most four completed
  pairs avoids persisting a second copy of the evolving policy state.
- 05:40. Included the date in exposure counts because an identical grid and clue
  choice can recur beside different news. Maintained incremental frequency leaders
  for the live report and separate block comparisons for the two date ranges.
- 05:45. All 16 tests passed on Python 3.11 and 3.14. The invented first block
  yielded five pairs, 24 player executions, six reused results, 106 adaptive attempts
  and 14 skipped slots. After the initial equality check it improved once, regressed
  once and tied twice. These figures test accounting only. No actual news was read.
- 05:47. Comparing serialized output exposed tiny interpreter-dependent differences
  in forecast sums. Switched floating-point reductions in layout scoring, policy
  forecasts and calibration to `math.fsum`. Both interpreters passed the same 52
  suite, policy, layout and edition tests. With `PYTHONHASHSEED=17` on Python 3.14
  and `PYTHONHASHSEED=53` on Python 3.11, all 20 records from the two-block test,
  their full replays and the report agreed exactly. To repeat the shorter check,
  run both examples above in order and compare the digest below across environments.

```python
from news.edition import digest

print(digest([rows, report, detail]))
```
