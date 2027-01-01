# How does a larger reading set affect the same puzzle?

**The full edition added 21 correct entries but left 16 fewer reader scores
in the target range.** Across 80 frozen puzzles, all three readers solved
five or six entries on 14 puzzles with ten articles per topic, ten puzzles
with 100 per topic and nine with full coverage.

This is the fixed-puzzle comparison in the [scale study](../research/scale.md).
The creator always draws from the small pool and starts from its initial
estimates. Only the reader's news changes. The [paired trials](scale.md)
ask a different question by also letting the creator choose from more stories
and learn from play.

## Paired results

Each column covers the same 80 puzzles, 240 reader scores and 1,920 possible
entries. We count each dated reading set once. Each cap applies separately
to sports, entertainment, current affairs and other.

| Measure | 10 per topic | 100 per topic | Full |
| --- | ---: | ---: | ---: |
| Articles across ten dates | 400 | 2,482 | 3,178 |
| Correct entries | 1,415 | 1,432 | 1,436 |
| Scores below five | 31 | 32 | 33 |
| Scores of five or six | 134 | 122 | 118 |
| Scores above six | 75 | 86 | 89 |
| Mean distance outside 5–6 | 0.546 | 0.608 | 0.625 |
| Puzzles with all three scores in band | 14 | 10 | 9 |
| Early stops | 14 | 15 | 15 |
| Stops on the final entry | 21 | 18 | 18 |
| Entries skipped | 17 | 18 | 18 |
| Blank attempts | 488 | 459 | 455 |
| Incorrect nonempty guesses | 0 | 11 | 11 |
| Blanks from close alternatives | 17 | 23 | 22 |

From ten to full, 33 scores rose, 196 held and 11 fell. Readers gained
38 hits and lost 17. Scores moved closer to five or six in seven cases
and farther away in 26. Most of the net loss in target scores came from
the high end. The number solving seven or eight rose by 14, while the
number solving fewer than five rose by two.

Distance counts how many words a reader falls short of five or exceeds
six. The mean rose from 0.546 to 0.625. Each date supplied eight puzzles,
so weighting by puzzle and by date gives the same result. Distance rose
on seven dates and held on three. A recorded blank counts as a miss.
Only a stop before the eighth attempt leaves entries unplayed.

### By reader

Each row covers 80 plays and 640 possible entries. The sports reader
accounted for 11 of the 16 fewer scores in range. The [saved counts](reading_counts.json)
include score distributions, selection seeds, topic counts and replay digests.

| Reader | Budget | Correct | In band | Scores of 7 or 8 | Early stops | Last-entry stops | Entries skipped |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Sports | 10 | 488 | 47 | 27 | 6 | 9 | 8 |
| Sports | 100 | 496 | 37 | 35 | 8 | 7 | 10 |
| Sports | Full | 497 | 36 | 36 | 8 | 7 | 10 |
| Entertainment | 10 | 430 | 45 | 15 | 8 | 12 | 9 |
| Entertainment | 100 | 434 | 44 | 17 | 7 | 11 | 8 |
| Entertainment | Full | 435 | 44 | 17 | 7 | 11 | 8 |
| Current affairs | 10 | 497 | 42 | 33 | 0 | 0 | 0 |
| Current affairs | 100 | 502 | 41 | 34 | 0 | 0 | 0 |
| Current affairs | Full | 504 | 38 | 36 | 0 | 0 | 0 |

### By clue and source access

The [creator's five forecast categories](../../creator/policy.py) distinguish
the text a reader can access and how directly the headline supports a clue.
The reader sees no category labels. Slots include skipped entries.
The [paired wording test](variant_study.md) explains the partial hint rule.

| Access to the target story and hint | Slots | Hits at 10 | Hits at 100 | Hits at full |
| --- | ---: | ---: | ---: | ---: |
| Full text, direct | 365 | 359 | 360 | 360 |
| Full text, indirect | 275 | 261 | 258 | 258 |
| Headline, strong | 638 | 631 | 631 | 632 |
| Headline, partial | 356 | 164 | 177 | 180 |
| Headline, low | 286 | 0 | 6 | 6 |

From ten to full the partial group gained 16 solves and the low group
gained six. These groups also accounted for ten of the 11 wrong nonempty
guesses at full coverage. Readers may use crossings and evidence from
other stories. These counts describe the selected boards and cannot
isolate the effect of changing a clue.

## How extra headlines helped and hurt

The [reader](../../solver/reader.py) ranks words of the right length using
the clue and reading set. After play we reconstruct that ranking before
crossings on all eight clues, including those never attempted. A headline
rival is a distinct wrong spelling whose strongest supporting passage is a
title. A new rival was absent from the smaller ranking, including body
matches. One spelling can count once per reader and slot.

| Reading change | Slots gaining a headline rival | New headline rivals | Correct initial leaders displaced by new headline rivals | Changed attempt sequences |
| --- | ---: | ---: | ---: | ---: |
| 10 to 100 | 1,617 | 11,194 | 66 | 166 |
| 100 to full | 938 | 3,495 | 3 | 38 |
| 10 to full | 1,683 | 14,960 | 67 | 170 |

These counts include weak rivals below the guessing threshold. Of the
17 hits lost from ten to full, **one** met a stricter test. With the same
crossing letters, the reader either guessed a new headline rival or left
a blank under the close-call rule with a new rival among the top two.

- **A rival won.** On 14 December, seed 5, the entertainment reader
  solved [2A, RUNS](https://allindia.news/news/khutkars-94-helps-goa-defeat-delhi-by-24-runs/)
  from Goa's winning margin over Delhi in the Vijay Hazare Trophy.
  At full coverage the reader guessed OPEN from a
  [Mumbai headline](https://allindia.news/news/mumbai-open-vijay-hazare-trophy-with-big-win-over-services/).
  Both attempts had no crossing letters. The score went from six to five,
  still in range.
- **A rival had no effect on the score.** On 12 December, seed 0,
  [KERALA](https://allindia.news/news/reel-from-kerala-chief-ministers-moving-escort-vehicle-sparks-criticism/)
  overtook [4D, ODISHA](https://allindia.news/news/majhi-sets-odisha-500-billion-economy-goal-for-2036/)
  in the sports reader's initial ranking. At `...S.A` the reader left a
  blank in both plays and finished on six both times.
- **A hit moved the score farther from target.** On 11 December, seed 0, the sports
  reader saw `...I.` at [5A, JOLIE](https://allindia.news/news/angelina-jolie-visits-varanasi-temple-attends-ganga-aarti-on-cruise/).
  The best match rose from 0.344449 to 0.362500, crossing the 0.35
  threshold. A blank became a hit, raising an already high score from
  seven to eight.
- **A hit became a blank.** On 13 December, seed 0, the sports
  reader solved [1A, GURU](https://allindia.news/news/guru-randhawa-waves-flag-at-delhi-show-says-no-country-better-than/)
  with `..R.` in the small set. At full coverage the reader reached
  that clue with no confirmed letters and only one matching term, then
  abstained. The overall score fell from six to four.

### When only headlines changed

From ten to full, just eight plays added headlines without adding article
bodies. All eight belonged to the entertainment reader on 13 December.
Four attempt sequences changed and one score rose by one. The other 232
pairs also added full articles, so those differences cannot be attributed
to headlines alone.

One example appears even at the intermediate cap. On 13 December, seed 5,
the entertainment reader stopped before reaching
[8A, MARSH](https://allindia.news/news/mitchell-marsh-pulls-out-of-ipl-2027-citing-family-commitments/)
with the small pool. At 100 per topic the reader reached it with `.A...`
and solved it. The score rose from three to four.

From 100 to full, all 696 extra articles were in current affairs. Sports
and entertainment readers gained only headlines on nine dates. In those
144 pairs, 13 attempt sequences changed and two scores rose by one. On
20 December both sets already contained all 221 stories.

## Coverage and limits

The three numbers in each series follow the budget order 10, 100, full.
Answers, variants and eligible grids refer to the small creator pool.
Each date supplies 24 scores. Distance sums measure the total over those
scores, in words.

| Dec 2026 | Articles | Answers | Variants | Eligible grids | Correct entries | Scores in band | Distance sums |
| --- | --- | ---: | ---: | ---: | --- | --- | --- |
| 11 | 40 / 269 / 376 | 54 | 76 | 22 | 142 / 152 / 152 | 13 / 11 / 11 | 11 / 14 / 14 |
| 12 | 40 / 248 / 296 | 54 | 74 | 76 | 130 / 132 / 132 | 14 / 14 / 14 | 13 / 13 / 13 |
| 13 | 40 / 237 / 258 | 52 | 67 | 43 | 117 / 105 / 105 | 15 / 9 / 9 | 15 / 20 / 20 |
| 14 | 40 / 241 / 296 | 52 | 65 | 16 | 142 / 140 / 142 | 16 / 16 / 15 | 10 / 11 / 12 |
| 15 | 40 / 261 / 358 | 65 | 92 | 14 | 115 / 125 / 124 | 14 / 15 / 14 | 12 / 11 / 12 |
| 16 | 40 / 263 / 356 | 69 | 86 | 34 | 140 / 143 / 146 | 19 / 17 / 15 | 5 / 7 / 9 |
| 17 | 40 / 261 / 386 | 62 | 84 | 24 | 165 / 166 / 166 | 7 / 7 / 7 | 21 / 22 / 22 |
| 18 | 40 / 226 / 323 | 69 | 86 | 113 | 168 / 171 / 171 | 5 / 4 / 4 | 25 / 27 / 27 |
| 19 | 40 / 255 / 308 | 56 | 65 | 17 | 149 / 151 / 151 | 18 / 16 / 16 | 8 / 10 / 10 |
| 20 | 40 / 221 / 221 | 58 | 75 | 104 | 147 / 147 / 147 | 13 / 13 / 13 | 11 / 11 / 11 |

The small pools contained 591 answers, 770 clue variants, 463 eligible
grids with distinct dated answer sets and 3,241 legal combinations.
The built-in fallback on 12, 13 and 17 December retained all three core
topics, a two-blank cap and no body blanks. Of 640 selected entries,
283 dated answers and 305 dated answer-clue pairs were distinct.
Shared material and repeated readers make observations dependent.

[Edition](../../engine/edition.py) ranks nested subsets using the sealed
full-day bank. Even the small pool benefits from full-day screening. Readers
receive all selected headlines and full text for their own topic. The
in-process [referee](../../solver/referee.py) reuses the reading index only
within a date, budget and reader. Each board starts with fresh decisions
and crossings. We check projected texts, board hashes, source membership
and legal plays. The results describe this deterministic reader. Human
solve rates remain unknown.

The examples are the first qualifying cases by date, seed, reader and slot
for ten versus full, plus the first headline-only score change across
budget pairs in date order. Clues and examples adapt
[AllIndia.news](https://allindia.news/license/) under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
See the [snapshot credits](../../data/README.md).

## Reproduce

Run offline from the repository root. The first command checks the
[saved counts](reading_counts.json). The second rebuilds them. Both
require all ten development news and bank pairs. Without flags the
[tool](../../tools/reading_study.py) prints counts for available dates.

```text
python -B -m tools.reading_study --require-all --check
python -B -m tools.reading_study --require-all --write
python -B -m unittest tests.test_reading_study
```

## Experiment log

- The protocol covers 11–20 December 2026. Use the initial priors and
  layout seed zero. Sample one layout per seed from zero through 255,
  stopping at eight distinct answer sets or all available sets. Freeze
  every puzzle before any reader runs. No learning or score-based retries.
- The [earlier study](https://github.com/Junaid2-7777/john-crossword/blob/727d526/docs/build/reading_study.md)
  covered 62 boards. With full reading it gained 20 solves and one score
  in range. That run used the preceding wording, subject labels and search.
  Replaying it in reverse order reproduced all 558 plays and view hashes.
- On 1 January 2027 the revised small pool first produced no eligible grid
  for 17 December. The [search](../../creator/layout.py) now prunes
  unavoidable personal-name limit violations earlier in its second pass.
  With the original seed and limits that date supplied 24 eligible grids.
  The revised study kept the reader, study settings and ten dates unchanged.
  The boards differ between revisions, so comparisons of reading budgets
  apply within each revision.
- The revised run made 720 reader plays in one process. On Windows Python
  3.14, planning took 10.01 seconds. Indexing, plays, validation and
  diagnostics took 0.57, 2.10 and 2.91 seconds by budget. A second run
  matched the full saved report, including the daily trace digests.
  Timings stay outside that report.
