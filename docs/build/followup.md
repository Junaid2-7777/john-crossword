# Does the fifth update transfer to later news?

The follow-up uses two additional dates to compare the checkpoint after all five
updates with the original creator. It stays separate from the five training
rounds and three final puzzles. Neither creator learns here.

## What happened on the two later dates?

**The trained creator came closer on both dates.** Average distance outside the
5–6 range fell from **1.000 to 0.500** per reader. Four of the six trained
reader scores reached the target, compared with two of six for the control.
Neither creator got all three readers into the range on the same day.

| News date | Trained scores | Fixed scores | Trained distance | Fixed distance |
| --- | --- | --- | ---: | ---: |
| 26 Dec 2026 | 6, 6, 7 | 6, 5, 8 | 1 | 2 |
| 27 Dec 2026 | 6, 6, 8 | 7, 7, 8 | 2 | 4 |

Scores are in sports, entertainment and current affairs order. Distance here
sums the three readers’ shortfalls below five and excesses above six. On
26 December, both boards gave 19 correct answers. Moving one solve from
the current affairs total to entertainment reduced the distance. On
27 December, the two sevens became sixes, which placed both readers on
target. **Current affairs still solved too many entries on both dates.**

On the 48 attempts from the trained boards, mean squared prediction error
fell from 0.1186 with the initial estimates to 0.0381 with the frozen rates.
Measured loss, which adds half the worst reader’s distance to each day's mean,
fell from 2.000 to 1.250. The trained readers left nine guesses blank and the
controls seven. All readers attempted all eight entries without reaching the
miss limit.

The [469 articles](../../data/README.md) supplied 125,434 body words and 237
clue variants. All four selections were recorded before the first play.
The [original report](../../data/results/ref-audit.json.gz) binds each to the
[training checkpoint](training.md). The [proof](../../data/results/proof-audit.json)
covers four boards, 12 isolated reader sessions and 96 attempts. Open
**Results → Evaluation → Follow-up** in the local app to inspect the scores
and replay each date.

The two dates are encouraging. They cannot undo the training tie, explain
which estimates caused the gain or establish a general advantage for future
editions. The [additional comparison](transfer_plan.md) tests how much
detail in the feedback matters on two other dates.

## Design

1. Verify the parent training report, including the counts from observed attempts.
   Reuse its seed, sample size, reader isolation and construction settings.
2. Prepare exactly two distinct later editions. Seal a learned choice and an
   initial choice on the same pool and layout sample for each date. All four
   decisions must be fixed before any reader starts.
3. Play all four boards with the same three reader personas. Even matching
   choices receive separate plays. Compare both dates, including the first.
4. Recompute the report from the traces. Verify against the original training
   report, daily articles, source-linked decisions and freshly isolated readers.
   Run the supplied puzzle checker on every board.

## Reading the result

One observation is a **date**. Each side gets six plays across two dates. On
each play, five or six solves have distance zero, four or seven have distance
one, and so on. A negative `summary.matched.mean_distance_delta` means the
trained creator came closer on average. The matched counts show whether the
trained creator improved, tied or regressed on each date. The Brier delta
compares forecasts from the two checkpoints on the same attempted slots of
the trained choice. Skipped slots provide no success labels.

Two dates can reveal a failure to transfer. They cannot establish a reliable
effect across all future editions. Report ties and losses alongside gains.
Keep the dates fixed before inspecting outcomes and keep them disjoint from
practice, training and the three final puzzles. The release schedule reserves
the dates in [AUDIT](../../engine/library.py). The lower-level runner checks
that both dates follow training. The caller owns the calendar and record of
previous access.

## Reproduce the comparison

Run `python -B -m unittest tests.test_followup` for an offline check using
invented articles. The tests include a regression, an unchanged choice,
tampered evidence, fresh reader processes and the original checker. A mock
library covers the request to rebuild inputs. A full source rebuild requires
the saved editions and syntax records.

With the decoded training report in `training` and the published reference
index and editions available locally, use the same [source checks](proof.md)
for both reports. The default library opens only released dates and practice
editions.

```python
from engine import followup, proof
from engine.library import AUDIT, Library

library = Library()
checks = dict(recompile=True, replay=True, check_wire=True)
proof.verify_sources(training, library, **checks)
report = followup.run(training, [library.edition(day) for day in AUDIT])
assert followup.verify(report, training)
receipt = proof.verify_sources(report, library, training=training, **checks)
assert receipt["wire_checks"] == 4 and receipt["replayed_plays"] == 12
print(report["summary"]["explanation"])
```

The [runner](../../engine/followup.py) accepts a synchronous `on_event`
callback. It emits four private `sealed` events in order, then attempts and
a completion for each puzzle. The IDs are `audit-1`, `audit-control-1`,
`audit-2` and `audit-control-2`. Returning a value never changes a decision.
Raising an exception aborts the run. The initial and final states of the
audit both equal the fifth training checkpoint. Each control uses the
original counts. Neither side records an update. Published runs inherit
isolated readers and run the supplied checker before each completion.

`followup.verify(report)` checks internal consistency, including the choices,
attempts, forecasts, paired scores and summary. Supplying the training report
also verifies its digest, five updates, dates, search settings and checkpoint.
The source proof needs that parent report. It reselects the decisions from
the library and checks the article links and reader views. The full options
above additionally rebuild the inputs, replay all 12 sessions and check all
four wire files. For a saved audit, pass the archived report directly to the
verification calls and compare its digest with the trusted release.
