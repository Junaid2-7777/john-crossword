# How does a larger reading set affect the same puzzle?

**The full edition added 20 solves across 186 reader-puzzle pairs. Only
one more score landed on five or six.** All three readers finished in that
band on 12 of 62 puzzles with ten articles per topic and 11 with the full
edition. More reading reduced early stops and introduced more wrong guesses.

This is the first comparison in the [scale study](../research/scale.md).
The creator always draws from the small pool. This test cannot tell us
what the creator gains from a wider choice of stories.

## Paired results

Each column covers the same 62 puzzles, three readers and 1,488 slots.
Article counts include each dated reading set once. Each cap applies
separately to sports, entertainment, current affairs and other.

| Measure | 10 per topic | 100 per topic | Full |
| --- | ---: | ---: | ---: |
| Articles across ten dates | 400 | 2,468 | 3,178 |
| Correct entries | 1,133 | 1,151 | 1,153 |
| Scores of 5 or 6 | 98 | 99 | 99 |
| Mean distance outside 5–6 | 0.645 | 0.645 | 0.640 |
| Puzzles with all three scores in band | 12 | 11 | 11 |
| Early stops | 8 | 3 | 3 |
| Stops on last entry | 23 | 22 | 21 |
| Entries skipped | 8 | 3 | 3 |
| Blank attempts | 344 | 317 | 315 |
| Incorrect nonempty guesses | 3 | 17 | 17 |
| Blanks from close alternatives | 16 | 20 | 23 |

From 10 to full, 26 scores rose, 154 held and six fell. Across individual
entries, 27 misses became hits and seven hits were lost. Ten scores moved
closer to the target and nine moved farther away. A blank is a recorded
miss. Reaching the stop threshold on the eighth attempt leaves no entries
unseen. Only earlier stops can skip entries.

**How we weight the dates matters.** The table gives each puzzle equal
weight. Giving each of ten dates equal weight instead, the share in band
was 52.3%, 49.9% and 49.9%, and mean distance was 0.666, 0.694 and 0.688.
On 17 December just one puzzle was eligible and one of its three readers
moved out of band. Neither weighting supports a reliable advantage for a
larger reading budget on this target.

### By reader

Each row covers 62 plays. The [saved counts](reading_counts.json) include
the full score distributions, selection seeds, topic counts and replay digests.

| Reader | Budget | Mean solved | In band | Early stops | Last-entry stops | Entries skipped |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Sports | 10 | 6.15 | 32 | 5 | 11 | 5 |
| Sports | 100 | 6.35 | 37 | 0 | 10 | 0 |
| Sports | Full | 6.39 | 36 | 0 | 10 | 0 |
| Entertainment | 10 | 5.65 | 28 | 3 | 12 | 3 |
| Entertainment | 100 | 5.63 | 28 | 3 | 12 | 3 |
| Entertainment | Full | 5.66 | 28 | 3 | 11 | 3 |
| Current affairs | 10 | 6.48 | 38 | 0 | 0 | 0 |
| Current affairs | 100 | 6.58 | 34 | 0 | 0 | 0 |
| Current affairs | Full | 6.55 | 35 | 0 | 0 | 0 |

### By clue and source access

These are the [creator's five forecast categories](../../creator/policy.py).
The reader sees no category labels. Each denominator includes every
scheduled slot in that category, including skips. The separate
[paired wording test](variant_study.md) explains the partial hint rule.

| Access to the target story and hint | Slots | Hits at 10 | Hits at 100 | Hits at full |
| --- | ---: | ---: | ---: | ---: |
| Full text, direct | 303 | 295 | 295 | 295 |
| Full text, indirect | 193 | 185 | 181 | 179 |
| Headline, strong | 528 | 518 | 518 | 517 |
| Headline, partial | 258 | 135 | 145 | 150 |
| Headline, low | 206 | 0 | 12 | 12 |

The partial group gained 15 solves from 10 to full. The low group gained
12 but had 11 wrong guesses at full reading. The reader can also use
crossings and evidence from other stories. These counts describe the
chosen boards and do not estimate the effect of rewriting a clue.

## What additional headlines changed

The [reader](../../solver/reader.py) ranks words of the right length using
the clue and reading set. After play we reconstruct that ranking before
crossings on all eight clues, including those never attempted. A headline
rival is a distinct wrong spelling whose strongest supporting passage is a
title. A new rival was absent from the smaller ranking, including body
matches. One spelling can count once per reader and slot.

| Reading change | Slots gaining a headline rival | New headline rivals | Correct initial leaders displaced by new headline rivals | Changed attempt sequences |
| --- | ---: | ---: | ---: | ---: |
| 10 to 100 | 1,216 | 9,401 | 24 | 128 |
| 100 to full | 773 | 3,242 | 0 | 47 |
| 10 to full | 1,274 | 12,880 | 24 | 134 |

The counts include weak rivals below the guessing threshold. None of the
seven hits lost from 10 to full met a stricter test of matching crossing
letters and either guessing a new headline rival or abstaining because
one appeared among the two closest alternatives.

- **Headlines alone.** From 100 to full, all 710 extra stories were current
  affairs. Sports and entertainment therefore received the same bodies.
  Their 108 expanded pairs produced 21 changed attempt sequences and
  four one-point gains, all on 14 December at seeds 3 and 5. The 16 pairs
  on 20 December already had identical readings and are excluded here.
  On 14 December, seed 3, the sports
  reader saw `...N...` both times at [8A, BURNHAM](https://allindia.news/news/uk-pm-burnham-meets-modi-at-g20-hails-trade-deal-as-new/).
  The evidence score rose from 0.348665 to 0.351528 across the 0.35
  threshold. The blank became a hit, moving the score from seven to eight.
  Extra headlines change the weights of existing clue terms.
- **A new wrong guess.** On 11 December, seed 0, the sports reader ranked
  [NAIDU](https://allindia.news/news/naidu-asks-officials-for-green-hydrogen-action-plan-in-andhra-pradesh/)
  first at 1D before crossings with the small set. An added
  [agriculture headline](https://allindia.news/news/andhra-pradesh-pays-mango-incentive-to-97-76-of-totapuri-farmers-says/)
  put MANGO ahead at full reading. At `.A...` the small run left the
  answer blank and the full run guessed MANGO. Both missed. On the same
  board [3A, JOLIE](https://allindia.news/news/angelina-jolie-visits-varanasi-temple-attends-ganga-aarti-on-cruise/)
  crossed the evidence threshold at `.O.I.` and the score rose from four
  to five.
- **An actual lost hit.** On 11 December, seed 8, the current affairs
  reader solved NAIDU at 1A with `N....` in the small set. The same
  letters at full reading gave a lead of 0.033963, below the 0.05
  minimum. The reader abstained and the score fell from eight to seven.

From 10 to full only two entertainment plays on 13 December expanded
headlines alone. Neither changed. The other 184 pairs also added full
articles, so those effects cannot be attributed to headlines alone.

## Coverage and limits

The three numbers in each series follow the budget order 10, 100, full.
Eligible grids and selected puzzles use the small creator pool. Each puzzle
supplies three plays and 24 slots at each budget.

| Dec 2026 | Articles | Answers | Variants | Eligible grids | Puzzles | Correct entries | Scores in band |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| 11 | 40 / 267 / 376 | 54 | 77 | 6 | 6 | 114 / 120 / 119 | 9 / 10 / 10 |
| 12 | 40 / 245 / 296 | 54 | 74 | 5 | 5 | 71 / 71 / 71 | 9 / 9 / 9 |
| 13 | 40 / 237 / 258 | 54 | 69 | 2 | 2 | 30 / 30 / 30 | 4 / 4 / 4 |
| 14 | 40 / 241 / 296 | 50 | 62 | 18 | 8 | 152 / 149 / 153 | 14 / 16 / 15 |
| 15 | 40 / 258 / 358 | 62 | 88 | 13 | 8 | 116 / 127 / 127 | 14 / 15 / 15 |
| 16 | 40 / 260 / 356 | 69 | 85 | 30 | 8 | 151 / 152 / 152 | 14 / 14 / 15 |
| 17 | 40 / 261 / 386 | 61 | 83 | 1 | 1 | 21 / 22 / 22 | 1 / 0 / 0 |
| 18 | 40 / 224 / 323 | 69 | 86 | 95 | 8 | 173 / 173 / 172 | 3 / 3 / 3 |
| 19 | 40 / 254 / 308 | 56 | 65 | 17 | 8 | 149 / 151 / 151 | 18 / 16 / 16 |
| 20 | 40 / 221 / 221 | 56 | 69 | 127 | 8 | 156 / 156 / 156 | 12 / 12 / 12 |

Across dates the small pools had 585 answers, 758 clue variants, 314
eligible grids with distinct dated answer sets and 2,455 legal combinations.
The 12 December search needed the built-in fallback. It retained all three
core topics, a two-blank cap and no body blanks. Among the 496 selected
entries, 242 dated answers and 254 dated answer-clue pairs were distinct.
Shared material and repeated readers make observations dependent.

[Edition](../../engine/edition.py) ranks nested subsets using the sealed
full-day bank. Even the small pool benefits from full-day screening. Readers
receive every title, plus full text for their own topic. The in-process
[referee](../../solver/referee.py) reuses the immutable reading index only
within a date, budget and reader. Each board starts with fresh decisions
and crossings. We check projected texts, board hashes, source membership
and legal plays. The results describe this deterministic reader. Human
solve rates remain unknown.

The examples are the first qualifying cases by date, seed, reader and slot
for 10 versus full, plus the first headline-only score change across budget
pairs in date order. Sources come from the
[credited AllIndia.news snapshots](../../data/README.md).

## Reproduce

Run offline from the repository root. The first command checks the saved
dates. The second rebuilds the [report](reading_counts.json) and requires
all ten sealed news and bank pairs. Without flags the
[tool](../../tools/reading_study.py) prints counts for available dates.

```text
python -B -m tools.reading_study --check
python -B -m tools.reading_study --require-all --write
python -B -m unittest tests.test_reading_study
```

## Experiment log

- 1 January 2027. Fixed the protocol for 11–20 December 2026. The initial
  eight-date run preceded the last two banks and the five-rate policy.
  The tables above use the complete rerun.
- Use the initial priors and layout seed zero. Sample one layout per seed
  from zero through 255, stopping at eight distinct answer sets or all
  available sets. Freeze every puzzle before any reader runs. No learning,
  score-based retries or changes to the other inputs.
- Increase only the reading budget. Record attempts, stop positions, misses,
  scores and headline competition. Add the five-category split, coverage
  and daily summaries without changing the selected puzzles.
- The ten-date run made 558 plays in one process with no external model
  calls. On Windows Python 3.14, planning took 5.24 seconds. Indexing,
  plays, validation and diagnostics took 0.48, 1.87 and 2.57 seconds per
  budget. Timings vary and stay outside the saved report.
- Replaying dates, budgets, readers and boards in reverse order with a
  fresh reading index per play matched all 558 records and view hashes.
