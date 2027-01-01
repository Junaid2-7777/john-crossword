# Changing one clue at a time

**The more headline-based wording raised target hits from 37 to 206
out of 208 trials for readers who could see only the target story's title.**
The reader with access to its body improved from 95 to 104 out of 104.
The change also yielded 20 solves on untouched clues, including 18 that
crossed the changed answer.

For an author aiming at five or six solves, the gain comes with a tradeoff.
Direct wording moved 58 scores into the target band and 37 out of it.
It helped readers who started below five, but increased the number above
six from 57 to 95. A title term that uniquely identifies an answer can
also make a crossing easier. Count that possibility when deciding which
clue to simplify.

## How the comparison works

The [tool](../../tools/variant_study.py) uses all ten development editions
from 11–20 December 2026 and their verified [clue banks](../../creator/bank.py).
For each pair, the puzzle ID, grid, answers, source references, reading
set and seven other clues stay identical. Only one clue string changes.
The three readers each play both versions from scratch. The 104 pairs
therefore yield 624 plays, with one specialist comparison and two
headline-only comparisons per target. Each reader still has full access
to other articles in its own topic.

The bank calls a clue **direct** if it is a title with a blank, or if at
least two distinct content terms occur in the title and cover at least
40% of the clue's content terms. The other wording is **indirect**.
The [forecast](../../creator/policy.py) uses those two categories for a
specialist. For readers with only the title, it also recognizes a
**partial hint** when at least 20% of terms match but fewer than two
terms or less than half match. Title blanks are always strong. Both direct
and indirect clues can therefore count as partial. Readers see none of
these labels.

The comparison isolates the effect of switching between these exact
strings in this deterministic engine. The strings can differ in syntax,
evidence and difficulty as well as title overlap. The experiment cannot
isolate a single linguistic feature or predict human solve rates.

## Results

A blank is a recorded attempt. A skipped target was never attempted
because the reader had already stopped.

| Target article access | Wording | Hit | Blank | Wrong | Skipped |
| --- | --- | ---: | ---: | ---: | ---: |
| Full | Indirect | 95 | 8 | 1 | 0 |
| Full | Direct | 104 | 0 | 0 | 0 |
| Headline | Indirect | 37 | 153 | 2 | 16 |
| Headline | Direct | 206 | 0 | 0 | 2 |

Of the 208 headline comparisons, both plays reached the target in 192.
The confirmed-letter pattern at the time of the attempt matched in 59
of those comparisons, with 49 additional hits for direct clues. For
specialists the patterns matched in 72 of 104 comparisons, with eight
additional hits. The clue can influence when it is attempted, so these
subgroups describe what happened after the change.

| Whole-puzzle measure | Indirect | Direct |
| --- | ---: | ---: |
| Correct entries across 312 reader-puzzle pairs | 1,577 | 1,775 |
| Below five | 109 | 50 |
| Five or six | 146 | 167 |
| Above six | 57 | 95 |
| Puzzles with all three readers in band, out of 104 | 8 | 12 |
| Mean distance outside 5–6 | 0.772 | 0.609 |
| Early stops | 63 | 27 |
| Stops on entry eight | 57 | 54 |
| Skipped entries | 90 | 37 |

The 198 additional solves comprise 178 target hits and 20 other hits in
17 paired plays. All 18 gains on crossing entries came after solving the
target. Two gains came on entries that did not intersect the target.
No previously solved slot was lost. Scores rose in 178 comparisons and
held in 134. Of the 312 scores, 90 moved closer to the target and 47
moved farther away.

## What the writer can change

Each row groups headline-only trials by the forecast category of the
two wording options. The direct wording added 113 hits across 118
comparisons that went from low to strong title support. **The forecast
category also missed meaningful differences.** On six boards where both
clues counted as partial, hits rose from two to ten across 12 comparisons.

| Indirect hint | Direct hint | Trials | Indirect hits | Direct hits |
| --- | --- | ---: | ---: | ---: |
| Low | Strong | 118 | 5 | 118 |
| Low | Partial | 4 | 0 | 4 |
| Partial | Strong | 74 | 30 | 74 |
| Partial | Partial | 12 | 2 | 10 |

Headline-only hits also varied when neither wording used a blank. A body
blank omits a word from a body sentence. A headline blank omits one from
the title.

| Indirect form | Direct form | Trials | Indirect hits | Direct hits |
| --- | --- | ---: | ---: | ---: |
| No blank | No blank | 26 | 9 | 26 |
| No blank | Headline blank | 100 | 25 | 100 |
| No blank | Body blank | 6 | 0 | 4 |
| Body blank | No blank | 26 | 2 | 26 |
| Body blank | Headline blank | 50 | 1 | 50 |

Indirect clues with zero shared title terms yielded 3/90 headline-only
hits. One shared term yielded 24/94 and two or more yielded 10/24. Those
last clues were below the 40% threshold. All direct clues in this sample
had at least two shared terms. These exploratory splits reuse the same
cases. Test the distinctiveness of the shared terms before treating all
partial hints as equally informative.

### Four examples from the frozen plan

- **Same crossing letters.** On 11 December the sports reader saw
  `F......` in both plays at [1D, FEDERAL](https://allindia.news/news/federal-bank-and-south-indian-bank-raise-deposit-rates/).
  A body blank about the bank's 18-month rate led to a blank attempt.
  A title blank about two banks raising deposit rates yielded FEDERAL,
  lifting the score from five to six.
- **An extra crossing solve.** On 11 December the entertainment reader
  guessed MANGO for the Andhra Pradesh chief minister at
  [7A, NAIDU](https://allindia.news/news/naidu-asks-officials-for-green-hydrogen-action-plan-in-andhra-pradesh/).
  A title blank about green hydrogen instead yielded NAIDU. This supplied
  the D in `...D...` at [4D, SANDERS](https://allindia.news/news/shedeur-sanders-award-puts-giants-draft-call-back-in-focus/).
  With just one clue term matching and no letters, the reader had passed
  on that unchanged clue. With the D, it solved it. The score rose from
  four to six.
- **A specialist gain and a skip.** On 12 December the current affairs
  reader left [8A, SHAH](https://allindia.news/news/amit-shah-to-lay-foundation-for-two-sugar-mills-in-bihar/)
  blank after a prompt asking for the name after Amit. A body blank about
  a two-day Bihar visit yielded SHAH and moved the score from four to five.
  The sports reader stopped after seven attempts in both versions and
  never reached 8A.
- **Two partial hints.** On 14 December the entertainment reader had
  `...` both times for [5D, SAI](https://allindia.news/news/sai-sudharsan-hits-231-vaibhav-sooryavanshi-102-in-rajkot/).
  A prompt for the name before Sudharsan gave a blank. A clue combining
  Sudharsan with 231 runs off 153 balls yielded SAI. The score rose from
  two to three.

These are the first qualifying observations in plan and reader order.
The [paired counts and example traces](variant_counts.json) include
the changed crossing, letter patterns, attempts and source links. All
reports come from the [credited AllIndia.news snapshots](../../data/README.md).

## Coverage and limits

Each row gives the number of candidate answers and dated events with two
clues in the complete bank, eligible grids in the bounded search, pairs
tested, and hits under indirect and direct wording. The last column counts
scores of five or six across all three readers under each wording.

| Dec | Articles | Paired answers | Paired events | Grids | Tested | Headline hits | Scores in band |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 11 | 376 | 37 | 27 | 34 | 17 | 6 → 34 | 26 → 27 |
| 12 | 296 | 33 | 20 | 11 | 7 | 0 → 12 | 4 → 10 |
| 13 | 258 | 22 | 14 | 6 | 1 | 0 → 2 | 1 → 2 |
| 14 | 296 | 32 | 23 | 35 | 9 | 2 → 18 | 14 → 18 |
| 15 | 358 | 47 | 26 | 18 | 8 | 2 → 16 | 4 → 10 |
| 16 | 356 | 31 | 24 | 63 | 16 | 10 → 32 | 27 → 27 |
| 17 | 386 | 39 | 27 | 9 | 2 | 0 → 4 | 1 → 3 |
| 18 | 323 | 30 | 19 | 160 | 18 | 11 → 36 | 30 → 31 |
| 19 | 308 | 16 | 13 | 62 | 12 | 3 → 24 | 20 → 19 |
| 20 | 221 | 20 | 15 | 119 | 14 | 3 → 28 | 19 → 20 |

Of 208 dated events with paired answers, 130 had a two-option slot among
the 517 eligible grids. The procedure found 104 pairs on distinct dated
grids with both wordings permitted and the other seven clues fixed.
These covered 93 spellings, 50 current affairs events, 44 sports and
ten entertainment. Headline hits rose on every date. In-band counts rose
on eight, held on one and fell on one. Some dates contributed only one
or two pairs. The bounded search favours feasible crossings. Repeated
background stories, particular choices of the seven other clues and two
headline readers per board limit generalization.

[Layout generation](../../creator/layout.py) enforces three topics, eight
different events and a connected 9×9 grid. The tool checks the mounted
date, article, topic and evidence offsets. Both variants must independently
pass normal policy checks for answer leakage, gaps, name requests and
personal clues. The study never uses the sparse-edition fallback.

The [referee](../../solver/referee.py) uses one immutable reading index per
date and persona. Each play starts fresh decisions and crossings. We check
the public board and evidence hashes, run the unchanged
[validator](../../creator/validation.py) on both versions and reject
changes to hashed inputs during the study.

## Reproduce

Run offline from the repository root. The first command replays the saved
window. The second rebuilds the report for all ten development dates.
Without flags the tool prints the original three-date subset to standard
output and leaves the saved report alone.

```text
python -B -m tools.variant_study --check
python -B -m tools.variant_study --all-development --write
python -B -m unittest tests.test_variant_study
```

## Experiment log

- 1 January 2027. Fixed the protocol on 18–20 December, then extended
  it to 11–20 December with the complete banks and five-rate policy.
  Use full sealed readings, seed zero, up to 256 layouts and 50,000
  search nodes per date.
- Prefer events with fewer possible grids. Take one target per dated
  event and at most one target per grid. Try higher-quality grids first,
  then prefer fewer blanks and higher combined quality in the seven fixed
  clues. Cap the search at 8,192 paired checks and 32 accepted pairs
  per date. Freeze all cases before play. Never train or select by score.
- Count every outcome, including blanks, wrong guesses and skipped slots.
  Separate the target from untouched entries. The ten-date run added
  daily counts, forecast categories and examples of same-category gains
  and direct clues skipped. None of these diagnostics changes selection.
- The ten-date search used 1,135 paired checks and reached neither
  per-date cap. The final Windows Python 3.14 run took 9.76 seconds in
  one process with no external model calls. Reversing the dates, boards,
  variants and reader order with a fresh reading index for every play
  reproduced all 624 records.
