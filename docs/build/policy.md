# Choosing a shared crossword and learning from attempts

[The creator](../../creator/policy.py) keeps a round number and five pairs of hit and
miss counts. A [matched practice study](learning_study.md) split one more group out
of the [original design](../research/learning.md). The only new signal is how much of
the clue appears in the story's title. The reader never sees these labels.

| Reading access | Clue group | Starting hits / misses |
| --- | --- | ---: |
| Full story | Direct | 5 / 1 |
| Full story | Indirect | 4 / 2 |
| Headline | Strong | 4 / 2 |
| Headline | Partial | 3 / 3 |
| Headline | Low | 2 / 4 |

For word counts use distinct informative terms after removing common filler.
For a reader with the full story, a direct clue uses a blank in the title or
shares at least two terms covering at least 40% of the clue. Other clues are
indirect. For a headline reader, strong support raises the fraction to 50%
with the same two-term minimum. A title blank is always strong. Of the rest,
those with at least 20% overlap are partial. All others have low support.
These priors smooth the initial estimates. Shared clues, crossing letters
and early exits make independent-trial uncertainty estimates unreliable.

## Before the first guess

1. The caller supplies one day's accessible, evidence-backed candidates and layouts.
   The policy scans each grid independently, requires all three core topics and eight
   distinct events, and drops clues containing their own normalized answer or a whole
   word matching another answer. It preserves the original zero-based variant index.
   Access and evidence checks belong upstream. The policy never opens an article.
2. Enumerate the Cartesian product of remaining clue choices. Reject any combination
   with more than two fill-in excerpts, two explicit first or last name requests,
   or four role, name, batting, bowling or cast clues combined. These editorial limits
   apply before forecasting.
   A reader's five clue counts determine its sorted sequence of probabilities at
   every checkpoint. Identical count vectors for all three readers always imply
   identical predicted loss. The pool can keep just the editorial winner for each
   such group per layout. It still counts all eligible combinations.
3. For a capped selection, sort layouts by SHA-256 of the decimal seed, a colon and
   the layout hash. Retain the first requested number, then merge the editorial
   winners across those layouts. The pool and subset digests are independent of
   learned counts. Identical inputs produce the same selection after JSON replay.
4. Forecast in decreasing probability order, then grid number with Across first.
   Each hit resets the miss streak. Each miss advances it. The terminal distribution
   absorbs the first streak of 3, 4 or 6 misses, including on the last slot.
   A reader pays the expected distance from 5–6 solves. Minimize the mean of these
   costs plus half the worst cost. This is exact for independent outcomes in the
   forecast order. The blind reader makes its own choices and can use crossings.
5. Within 1e−12 of minimum loss, prefer more core topics with two or more entries,
   fewer fill-in clues, more distinct construction rules, fewer explicit name requests,
   fewer single-crossing
   indirect entries, more cross-topic intersections, more distinct
   opening words, then higher average quality across layout, answers and chosen clues.
   The final tie is the grid hash followed by the ordered variant indices. The runner-up
   is the best alternative with a different three-reader count profile.

Each selection carries the choice, grid, pool, sample and state hashes. It records both
the active and frozen estimates **for the same selected clues**, including every word
probability, forecast order, probabilities of 0–8 solves, expected solves, expected
distance, stop probability and probability of reaching the band.

In Learning, select a reader and a score to inspect all hit and miss sequences
that lead to it. The browser [enumerates the branches](../../web/lib/probability.ts)
independently of the creator's dynamic program. It checks every score probability,
the total, both expectations and the band and stop probabilities against the saved
values before showing the chart. Dark marks use the initial rates on these clues
in their own forecast order. The separate control can select a different puzzle.

## After three completed plays

[Independent replay](../../creator/validation.py) checks the actual attempts against
the key and every previously revealed letter. A wrong answer and a blank each add one
miss. Unreached entries add nothing. Only the selected board's attempts enter
`update`. A stale checkpoint or altered word fails before counts change. The caller
persists dates and ensures a date is used once. The five updated ratios come directly
from integer counts. The record reports changed counts, per-attempt labels and the
largest movement in estimated rate.

Compare the observed mean distance against a frozen creator choosing from the same
daily subset. The first day must agree. Count improvements over days 2–5. Separately,
compare both states' Brier errors on the adaptive board's reached slots. The two
comparisons answer different questions. Lower prediction error can coexist with a
worse selection. The order diagnostic counts reversals among attempted pairs only.

## Build log · 1 January 2027 IST

- 04:24 — Reviewed the [design](../design.md), [scale plan](../research/scale.md),
  [synthetic stress test](../research/stress-test.md) and the unchanged assignment checker.
- 04:30 — [Fourteen tests](../../tests/test_policy.py) passed with
  `python -B -m unittest tests.test_policy`. Independent enumeration checked the
  256 binary outcomes per probability sequence and all 256 cue assignments across
  two topic mixes and five rate settings. Tests also replay five serialized rounds,
  reject incomplete plays and reproduce the documented example. Its 23 observed
  attempts moved the selected loss from preferring A at 0.8874 to B at 0.7657.
- 04:33 — On Windows with Python 3.14.7, 256 synthetic grids with two options per
  slot yielded 65,536 combinations in 2,720 profiles. Preparation took 0.27 s.
  Across 2,500 selections with fresh synthetic counts, 16-layout samples took
  23.53 s (median 9.22 ms, 95th percentile 12.05 ms). The entire pool took
  32.32 s (median 12.60 ms, 95th percentile 16.14 ms). This times selection only.
  To repeat, use `tests.test_policy._pool(256)`, set slots 1–3 to the three core
  topics in reader order and draw the remaining topics from those three plus other
  with `random.Random(246)`. For each sample size reset `random.Random(2027)`,
  draw each count with `randrange(3, 80)` in cell order and select with seeds 0–2499.
  The two sample sizes yielded 1,021 and 232 distinct IDs respectively. Varying a
  subset changes which boards are eligible. These timings say nothing about
  performance on news or whether learning helps.
