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

The [clue editor](../../creator/bank.py) counts distinct informative terms
after removing common filler. Overlap is the fraction of these clue terms
that also occur in the source headline.
For a reader with the full story, a direct clue uses a blank in the title or
shares at least two terms covering at least 40% of the clue. Other clues are
indirect. For a headline reader, strong support raises the fraction to 50%
with the same two-term minimum. A title blank is always strong. Of the rest,
those with at least 20% overlap are partial. All others have low support.

Each group starts with six prior observations. Its estimated chance of a hit
is the total hits divided by all hits and misses, including those priors.
Shared clues, crossing letters and early exits make independent-trial
uncertainty estimates unreliable.

## Before the first guess

1. The [edition](edition.md) checks access and supplies one day's candidates and
   layouts from eight distinct stories and event groups per grid. The policy
   rescans each grid and drops clues containing their own normalized answer or
   a whole word matching another answer. It preserves each variant's original
   zero-based index. The policy never opens an article.
2. Enumerate the remaining combinations. The ordinary pool requires all three
   core topics and allows up to two fill-in excerpts. The
   [fallback for sparse days](#when-the-ordinary-pool-is-empty) can relax these
   two rules. Every pool allows at most two explicit name requests and four
   entries about people. Name requests include first or last names and
   prompts asking what comes before or after part of a name.
   An entry counts once toward the four-person limit if it
   asks for a name, its answer is tagged as a person, or its rule is
   `role_name`, `named_subject`, `batting`, `bowling`, `cast` or `contract`.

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
5. Apply the editorial tie-breaks below to choices within 1e−12 of minimum
   loss. The runner-up is the best alternative with a different three-reader
   count profile.

### When the ordinary pool is empty

The [edition builder](../../engine/edition.py) keeps the initial layouts and
may use the remaining search budget for [a second pass](geometry.md#second-pass-for-sparse-days).
Before forecasting, it compares the surviving combinations in this order.

1. Cover all three core topics if possible. A grid needs at least two.
2. Minimize the number of fill-in clues beyond two. Zero, one and two tie.
3. Minimize fill-ins drawn from the body of a story. Only the
   `headline_gap` rule counts as a headline fill-in.

Keep only the best tier across both passes. For duplicate sets of eight
answers, keep the highest-quality eligible layout, breaking ties by the
smaller grid hash. Apply the original layout limit in that same order.
The manifest records the tier in `fallback.tier` as `missing_topics`,
`gap_limit` (at least two) and `detail_gaps`. Both creators draw from
this same pool. [Tests](../../tests/test_sparse.py) cover each relaxation
and the case where no grid qualifies.

### How equal forecasts are resolved

Use the first preference that separates the choices.

1. More core topics with at least two entries.
2. Fewer entries beyond two that request a name, use a fill-in or have an
   abbreviation as the answer. Count an entry only once even if it qualifies
   in several ways.
3. Prefer up to three entries about people over four.
4. Fewer fill-ins, then more distinct clue-writing rules, then fewer explicit
   name requests.
5. Fewer indirect entries with only one crossing, then more cross-topic
   intersections, then more distinct opening words.
6. Higher average of three scores, giving equal weight to the layout, mean
   answer quality and mean quality of the chosen clues.
7. Smaller grid hash, then the ordered variant indices in ascending
   lexicographic order.

### What the reader forecast shows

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

### Check one change by hand

The [learning tests](../../tests/test_policy.py) use invented guesses so
the arithmetic is easy to check. The three readers score 4, 5 and 7. The
sports reader stops with one clue untried. Of the 23 attempts, five had low
headline support and only one of those succeeded. Add one hit and four
misses to the starting two hits and four misses. The estimated success
rate falls from 2/6 to 3/11. No reader tried a partial headline hint, so
that estimate stays at 3/6.

The next selection offers two wordings for 4D on the same grid. All seven
other clues stay fixed. After the full update, the preferred wording
changes. Lower forecast loss wins.

| Rates | Direct 4D | Indirect 4D |
| --- | ---: | ---: |
| Initial | **0.8874** | 0.9203 |
| Updated | 0.8146 | **0.7657** |

Run `python -B -m unittest tests.test_policy.LearningTests` to check the
counts and the choice. This example demonstrates a change in selection.
For measured outcomes on news, compare the two played puzzles in
[Try the rates](decision.md).

The [mixed-cue test](../../tests/test_mixed_policy.py) gives each reader
all five groups in one puzzle. It tries all 256 wording combinations and
uses all 256 hit or miss paths to check each forecast independently.
Changing only the partial headline estimate changes the winning combination
on this invented grid.

## Build log · 1 January 2027 IST

The following figures and reproduction steps describe revision `6cacd09`,
which had four rate groups. The fifth group came later. The
[current tests](../../tests/test_learning_study.py) also check that a partial
hint changes the headline reader's group while preserving the specialist's
direct or indirect label.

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
