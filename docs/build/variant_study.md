# Changing one clue at a time

**Direct wording added 151 correct entries and just one more score in the
five-to-six range.** Of 261 reader comparisons, 35 moved into range and 34
moved out. For the readers who saw only the target article’s headline, the
number in range stayed at 100 of 174. The readers who could read the full
article accounted for the one extra score in range.

The distinction matters when the creator chooses a clue. A title that
points clearly to the answer can rescue a reader stuck on four solves.
It can also push a reader from six to seven. A newly solved crossing can
amplify either effect. Across the 87 boards, the number where **all three**
readers finished in range rose from 13 to 17.

## What changed between the two plays

The [study](../../tools/variant_study.py) uses the ten practice editions
from 11–20 December 2026. Each pair differs in exactly one clue. The puzzle
ID, grid, answers, sources, reading set and seven other clues stay fixed.
Each reader plays each version from scratch. That gives 522 plays grouped
into 261 paired comparisons. For each changed answer, one reader can see
the full article and two see just its headline. All three still have full
access to other articles in their own subject.

The [clue bank](../../creator/bank.py) calls a clue **direct** if it is a
headline with a blank, or if at least two distinct content terms occur in
the headline and cover at least 40% of the clue’s content terms. The other
wording is **indirect**. For readers with full access the
[forecast](../../creator/policy.py) uses those two labels. For readers with
headline access it uses three levels.

- **Strong** covers headline blanks and clues sharing at least two terms
  that cover at least half the clue’s content terms.
- **Partial** covers the remaining clues with at least 20% overlap. Both
  direct and indirect wording can fall in this group.
- **Low** covers the remaining clues.

The readers never receive these labels. The experiment measures the effect
of changing a particular string for this fixed retrieval player. Wording
can differ in syntax and supporting facts as well as title overlap. This
comparison cannot isolate a single linguistic feature or predict human
solve rates.

## Solving the changed entry

| Target article access | Wording | Hit | Blank | Wrong | Skipped |
| --- | --- | ---: | ---: | ---: | ---: |
| Full | Indirect | 82 | 3 | 2 | 0 |
| Full | Direct | 87 | 0 | 0 | 0 |
| Headline | Indirect | 30 | 135 | 3 | 6 |
| Headline | Direct | 170 | 4 | 0 | 0 |

A blank counts as an attempt and a miss. The reader skips an entry only
when it stops before reaching it. Both versions reached the changed entry
in 168 of 174 headline comparisons. In 60 of those, the reader had exactly
the same confirmed letters at the time of the attempt. Direct wording
added 48 hits in this subgroup. Specialists had matching letters in 59
of 87 comparisons, with four additional hits. Wording can affect attempt
order, so these subgroups depend on how the plays unfolded.

## Solving the whole puzzle

| Measure | Indirect | Direct |
| --- | ---: | ---: |
| Correct entries across 261 plays per version | 1,357 | 1,508 |
| Below five | 67 | 32 |
| Five or six | 160 | 161 |
| Above six | 34 | 68 |
| Boards with all three in range, out of 87 | 13 | 17 |
| Mean words outside 5–6 per play | 0.540 | 0.467 |
| Gave up before entry eight | 33 | 14 |
| Gave up on entry eight | 50 | 36 |
| Entries skipped | 46 | 16 |

Readers gained 145 hits on the changed entry and six hits on unchanged
entries. All six additional hits came after solving the changed answer
and crossed it. No previously solved slot was lost. Scores rose in 145
comparisons and held in 116. Of the 261 scores, 54 moved closer to the
target and 40 moved farther away. The sports reader gives up after three
consecutive misses, the entertainment reader after four and the current
affairs reader after six. The sports reader can therefore solve five
entries, miss the last three and finish in range while giving up.

## Which clues helped headline readers?

Going from low to strong headline support added 90 hits across 92
comparisons. Even two clues in the same forecast category can differ.
On six boards where both clues counted as partial, hits rose from four
to ten across 12 comparisons.

| Indirect hint | Direct hint | Trials | Indirect hits | Direct hits |
| --- | --- | ---: | ---: | ---: |
| Low | Strong | 92 | 2 | 92 |
| Low | Partial | 4 | 0 | 4 |
| Partial | Strong | 66 | 24 | 64 |
| Partial | Partial | 12 | 4 | 10 |

Some direct clues take the form of a headline with one word removed.
A body blank removes a word from a sentence in the full article. Even
when neither clue contained a blank, the direct wording added 15 hits
across 30 comparisons.

| Indirect form | Direct form | Trials | Indirect hits | Direct hits |
| --- | --- | ---: | ---: | ---: |
| No blank | No blank | 30 | 11 | 26 |
| No blank | Headline blank | 82 | 16 | 82 |
| No blank | Body blank | 4 | 0 | 4 |
| Body blank | No blank | 28 | 2 | 28 |
| Body blank | Headline blank | 30 | 1 | 30 |

Headline readers solved zero of 64 indirect clues with no shared title
terms, 21 of 84 with one term and nine of 26 with at least two. In that
last group the terms covered less than 40% of the clue. Every direct
clue in this sample shared at least two terms. These breakdowns reuse
the same comparisons.

### Four examples from the recorded plan

- **A seventh solve.** On 11 December the sports reader saw `V........`
  both times at [1A, VELLALORE](https://allindia.news/news/coimbatore-officials-review-sewage-plant-works-at-ukkadam-and-vellalore/).
  A clue about a Ward 99 plant’s treatment capacity led to a blank.
  A headline naming Coimbatore and Ukkadam supplied enough evidence for
  the reader to solve it and move from six to seven.
- **An extra crossing.** On 11 December the entertainment reader left
  [4A, CHOPRA](https://allindia.news/news/chopra-says-ipl-2027-auction-key-for-malik-and-unadkat/)
  blank when prompted with the former India batter’s first name. A clue
  about the IPL auction, Malik and Unadkat made CHOPRA the first solve.
  The C gave the reader `..C......` at [1D, MICROSOFT](https://allindia.news/news/microsoft-issues-emergency-fix-for-actively-exploited-windows-server-flaw/).
  The reader solved that unchanged clue next. Its earlier attempt with
  `....O....` had left two close candidates. The score rose from two to four.
- **A specialist’s wrong guess.** On 11 December the current affairs
  reader guessed UTTAR for [1A, NAIDU](https://allindia.news/news/naidu-asks-officials-for-green-hydrogen-action-plan-in-andhra-pradesh/)
  when asked for the Andhra Pradesh chief minister’s surname. A headline
  about the green hydrogen action plan yielded NAIDU. The reader had no
  crossing letters either time. Both scores, five and six, were in range.
- **Two partial hints.** On 19 December the sports reader had `..A`
  at [1A, GOA](https://allindia.news/news/goa-launches-ai-kiosk-to-answer-scheme-questions-in-four-languages/)
  in both plays. Both clues asked where Pramod Sawant launched an AI
  kiosk. Removing “citizen help” from the longer wording moved the reader
  from a blank to GOA and from four to five solves.

These are the first qualifying cases in plan and reader order for the
matching-letter gain, changed crossing, specialist gain and partial-hint
gain. The [paired counts and example traces](variant_counts.json) include
attempts, patterns and links to the [credited news](../../data/README.md).

## Coverage and limits

Paired answers and events count those with both wordings in the day’s
clue bank. Grids are eligible layouts found in the bounded search.
Tested counts pairs with both wordings legal on the same grid. The
last two columns show indirect → direct, with the last counting scores of
five or six across all three readers.

| Dec | Articles | Paired answers | Paired events | Grids | Tested | Headline hits | Scores in band |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 11 | 376 | 37 | 27 | 46 | 13 | 0 → 24 | 24 → 23 |
| 12 | 296 | 33 | 20 | 15 | 2 | 0 → 4 | 5 → 4 |
| 13 | 258 | 22 | 14 | 2 | 1 | 0 → 2 | 1 → 2 |
| 14 | 296 | 33 | 24 | 39 | 9 | 2 → 18 | 14 → 13 |
| 15 | 358 | 46 | 25 | 7 | 2 | 0 → 4 | 3 → 4 |
| 16 | 356 | 32 | 24 | 74 | 14 | 9 → 28 | 28 → 28 |
| 17 | 386 | 39 | 27 | 8 | 4 | 0 → 8 | 7 → 7 |
| 18 | 323 | 30 | 19 | 145 | 18 | 12 → 36 | 37 → 36 |
| 19 | 308 | 16 | 13 | 74 | 10 | 3 → 20 | 16 → 16 |
| 20 | 221 | 24 | 16 | 130 | 14 | 4 → 26 | 25 → 28 |

The ten editions contained 3,178 articles and 312 paired answers across
209 dated events. Of those events, 115 had a slot with two options
among the 540 eligible grids. The 87 accepted pairs covered 77
distinct spellings and 40 current affairs, 39 sports and eight
entertainment events. Headline hits rose on every date. Scores in range
rose on three dates, held on three and fell on four. Dates contributed
between one and 18 pairs. Feasible crossings, repeated background stories
and two headline readers on each board limit generalization.

[Layout generation](../../creator/layout.py) requires three topics, eight
distinct events and a connected 9×9 grid. The study checks dates, sources,
topics and evidence offsets. Both options must pass the usual checks for
answer leakage, blanks and personal clues. This study uses no sparse-day
fallback.

The [referee](../../solver/referee.py) prepares one immutable reading index
per date and persona. Each play starts with new decisions and no confirmed
letters. The tool checks the public board and reading hashes, validates
both versions with the [puzzle validator](../../creator/validation.py)
and rejects changes to the study inputs.

## Reproduce

Run offline from the repository root. The first command replays the saved
dates. The second replaces the report for all ten practice editions. Without
flags the tool prints the three-date pilot and leaves the saved file alone.

```text
python -B -m tools.variant_study --check
python -B -m tools.variant_study --all-development --write
python -B -m unittest tests.test_variant_study
```

## Experiment log

- On 1 January 2027 we extended the original 18–20 December protocol to
  all ten practice dates. Use full readings, seed zero, at most 256
  layouts and 50,000 search nodes per date. Prefer events with fewer
  possible grids. Take one target per dated event and at most one target
  per grid. Try higher-quality grids first, then prefer fewer blanks and
  higher combined quality in the seven fixed clues. Cap the search at
  8,192 paired checks and 32 accepted pairs per date. Freeze all plans
  before any play. No learning or score-based selection occurs.
- The [earlier study at 727d526](https://github.com/Junaid2-7777/john-crossword/blob/727d526/docs/build/variant_study.md)
  found 104 pairs and 624 plays. Direct wording increased the number of
  scores in range from 146 to 167 in that sample. The refreshed topic
  assignments and editorial rules changed which boards qualified. The
  same protocol now yields 87 pairs, with the count rising from 160 to
  161. The two samples differ, so comparing the gains cannot isolate the
  effect of any single code change.
- The refreshed search used 1,928 paired checks and reached neither
  daily cap. The write and verification runs took about ten seconds
  each on Windows with Python 3.14 and one CPU process. We also reversed
  the order of dates, pairs, wordings and readers and rebuilt the reading
  index before each play. Returning all 522 records to their original
  order reproduced every daily trace hash.
