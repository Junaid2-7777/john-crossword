# Five updates and three held-out puzzles

[The formal runner](../../engine/formal.py) accepts prepared [editions](edition.md).
It learns from five puzzles, freezes the resulting counts, then runs an independent
control on each of the same five days. A separate call consumes the frozen report
and three new editions. The runner never fetches articles, edits an edition, writes
to disk or reads the clock.

## Reproduce the lifecycle offline

From the repository root run `python -B -m unittest tests.test_formal`. The tests use
only invented articles. This shorter Python example exercises the same API.

```python
from engine import formal
from tests.test_formal import _held_out
from tests.test_suite import _first_block

training = formal.train(_first_block(), seed=77, sample_size=1, isolated=False)
assert formal.verify(training)
print(formal.improvement_log(training))

results = formal.finals(
    training, _held_out(), send_date="2026-12-21", isolated=False
)
assert formal.verify(results)
assert results["training_digest"] == training["digest"]
assert results["frozen_state"] == training["frozen_state"]
print(results["summary"]["explanation"])
```

The example uses the [development reader](player.md) to keep the check short.
For formal runs, leave `isolated=True` at its default. Every play then uses a fresh
reader process. Training takes 15 plays and the control takes 15 more, including
independent replays of identical choices. Finals take nine. The tests compare all
39 sessions to their development counterparts.

## Calling the runner

1. **Train.** Pass five distinct editions to `train(editions, *, seed=0,
   sample_size=None, isolated=True, on_event=None)`. The runner sorts the dates.
   Each choice uses the current counts, the supplied seed and either the full layout
   pool or the specified maximum sample size. The [policy](policy.md) sees only the
   current edition's pool. After all three plays, it adds hits and misses to the
   five count pairs. Skips add nothing. The fifth update is part of the frozen state.
2. **Compare.** The same call automatically selects and plays one control per day
   after freezing. Every control starts at the initial counts with the original
   edition, pool, sample and seed. Round one must reproduce the original decision.
   Identical choices must give identical attempts and audits. A control has no
   path to the learned state.
3. **Explain.** `improvement_log(training)` checks the report and generates Markdown
   with exactly five round headings. It gives each side's scores, measured distance,
   choice changes and a count-based explanation. For a changed choice, both boards'
   forecast losses use the same pre-play rates. The fifth entry records the freeze.
4. **Evaluate.** `finals(training, editions, *, send_date, on_event=None,
   isolated=True)` checks the training report first. Supply three distinct dates
   absent from training. All inputs must precede the supplied calendar send date
   and the last puzzle must be dated exactly one day before it. IDs `final-1`,
   `final-2` and `final-3` follow date order. The seed, sample size and fifth
   checkpoint are fixed. All three choices are sealed before the first guess.
   Each is recomputed and compared to its seal immediately before play.
5. **Inspect one checkpoint.** `evaluate_one(edition, frozen_state, *, puzzle_id,
   seed=0, sample_size=None, isolated=True, on_event=None)` returns one round with
   no update or control. This lower-level call has no date history. Only `finals`
   enforces the split and send-date constraints.

The caller owns the calendar, source freeze, record of prior access and storage.
It must check that each held-out date really is unseen, preserve the exact source
packs and code version, and use the actual submission date. Each final
`round["puzzle"]` is the [assignment JSON](../contract.md). Export this field alone
and run the supplied checker separately.

## Persistence events

Pass a synchronous `on_event(payload)` callback. Each payload is an independent
copy. Returning a value has no effect on play. Raising an exception aborts the run.
Keep these events private. A seal contains the full answer key and an attempt
can include a short piece of article text.

Every payload includes `event`, `phase` (`training`, `control` or `final`),
one-based `round`, `date` and `puzzle_id`. The three phases use IDs `round-i`,
`control-i` and `final-i`. A standalone non-final puzzle gets round 1.

| Event | Extra fields | When to save |
| --- | --- | --- |
| `sealed` | `choice`, `state_before`, `manifest_digest` | Before any attempt on the board. All three final seals arrive first |
| `attempt` | `persona`, `attempt` | Once per real commitment, including a blank. The audit item records the pre-guess pattern, evidence, guess, hit and streak |
| `completed` | `result` and, for a control only, `comparison` | After all three validated plays. Training includes the update. Its control arrives in the later phase |
| `frozen` | `frozen_state` | Once, immediately after training round five completes and before any control choice |

Persist a seal before acknowledging it and treat only a validated `completed`
event as a complete round. An interrupted attempt stream provides no substitute
misses. Join the later control result and comparison by round and date.

## Report schema

Both reports use `format=1`, `kind` (`training` or `finals`), `settings` with
`seed`, `sample_size` and `isolated`, ordered `days`, `manifests` keyed by date,
`rounds`, `initial_state`, `frozen_state`, `summary` and `digest`. Finals add
`training_digest`, `training_days` and `send_date`. Keep extra metadata alongside
the report because the verifier expects the versioned fields exactly.

Every round has `round`, `date`, `choice`, `puzzle`, `audits`, `metrics`,
`state_before` and `state_after`. The choice includes its selection settings,
state, sample identity and forecasts. A training round also includes `update`
with per-attempt observations, counts, before and after rates and an explanation,
a separate `control` round and the [paired comparison](../../creator/policy.py).
Each control preserves the initial state. Each final preserves the fifth state.

- Training `summary.adaptive` and `summary.control` cover all five days.
  `summary.matched` covers rounds 2–5. Its primary `mean_distance_delta` is learned
  minus control mean distance from the inclusive 5–6 target. Negative favors
  learning. The report keeps `improved`, `tied`, `regressed` and `changed` separately.
  `brier_delta` compares both pre-play estimates on exactly the adaptive attempts.
  A forecast gain alone cannot establish a better choice.
- The final summary holds a single set of metrics. Both reports give
  `actual_plays`, `personas` and a plain-language `explanation`. The shared
  [statistics](suite.md#reading-the-numbers) include solve histograms, target rates,
  distance, worst-reader penalty, stops, blanks and unvisited slots.
- `verify(report)` returns `True` or raises `ValueError`. It checks SHA-256 of
  [canonical JSON](../../news/acquire.py) excluding the report's own `digest`,
  manifest integrity, dates, boards, forecasts, attempt order, crossing patterns,
  stop streaks, observations, count changes, controls and summaries. It opens no
  packs. Keep a trusted copy of the digest outside the report. Recreating the
  exact eligible pool, verifying source text and reproducing each reader view
  require the original inputs.

## Decision log · 1 January 2027 IST

- 05:48. Chose independent control executions to check that identical inputs
  reproduce the same reader traces. All five updates precede the first control.
- 05:52. Exercised the complete sequence on invented stories. The training example
  had one improvement, one regression and two ties after day one. It reported
  unchanged mean distance. This is a test fixture, with no evidence about real news.
- 05:56. Checked audits before publishing completed rounds. All 17 tests passed
  on Python 3.11 and 3.14, including a corrupt audit, edited reports, interrupted
  callbacks, altered final choices and overlapping dates. Training and final
  digests, events and the generated log matched across the two interpreters.
