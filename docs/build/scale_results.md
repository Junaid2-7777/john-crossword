# Learning from the same ten news dates

With the revised clues and full news coverage, all three readers solved five or six words on **13,766 of 40,000** boards chosen by the learning creator (34.4%). The fixed creator reached the same target on **2,869** boards (7.2%). Mean distance from the target was 0.32157 words per reader with learning and 0.80673 with the initial rates.

The [original plan](scale.md) expanded the [pilot proposal](../research/scale.md) to 10,000 five-day trials at each of three reading budgets. The first run used [the original engine](https://github.com/Junaid2-7777/john-crossword/commit/ac8f1d7). After the [editorial review](editorial_review.md) we ran the same schedule with the revised clues. Both runs use the same ten December 2026 editions and the same reader code.

## Paired results after the first update

Each trial starts with the same five probability estimates. The learning creator updates after each puzzle. The fixed creator keeps the initial rates and sees the same options. The first decisions must agree. Excluding them leaves 40,000 pairs in rounds 2–5 per row. A score of five or six has distance zero. Four or seven has distance one. Δ is learning minus fixed in words per reader. Negative values favor learning. Joint counts mean all three readers hit the target on the same puzzle.

| Cap per topic | Version | Learning | Fixed | Δ distance | Joint learning | Joint fixed |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 10 | Original | 0.36852 | 0.78601 | -0.41749 | 12,012 | 2,565 |
| 10 | Revised | 0.32008 | 0.76162 | -0.44153 | 14,395 | 3,124 |
| 100 | Original | 0.34615 | 0.78134 | -0.43519 | 12,023 | 2,406 |
| 100 | Revised | 0.31974 | 0.80139 | -0.48165 | 14,022 | 2,947 |
| Full | Original | 0.34874 | 0.78903 | -0.44029 | 11,975 | 2,349 |
| Full | Revised | 0.32157 | 0.80673 | -0.48516 | 13,766 | 2,869 |

### Two blocks of dates

Each block supplies 20,000 matched decisions. Learning resets on 11 and 16 December. The Δ columns show the difference in mean distance within each block. Changed counts how often the creators chose different puzzles across both blocks. Closer, tied and farther compare total distance across the three readers.

| Cap | Version | 12–15 Dec Δ | 17–20 Dec Δ | Changed | Closer | Tied | Farther |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | Original | -0.11577 | -0.71922 | 28,335 | 21,435 | 16,882 | 1,683 |
| 10 | Revised | -0.09650 | -0.78657 | 28,319 | 21,297 | 17,153 | 1,550 |
| 100 | Original | -0.09275 | -0.77763 | 34,001 | 23,442 | 13,460 | 3,098 |
| 100 | Revised | -0.12173 | -0.84157 | 34,550 | 24,706 | 12,531 | 2,763 |
| Full | Original | -0.09717 | -0.78342 | 33,964 | 23,477 | 13,455 | 3,068 |
| Full | Revised | -0.12955 | -0.84077 | 34,533 | 24,750 | 12,534 | 2,716 |

### Misses, skipped clues and predictions

Misses include blank guesses. Skipped slots were never attempted because a reader stopped. Both Brier scores measure mean squared error on the **same attempted slots on the learning creator’s boards**. They compare updated probabilities with the original probabilities. Lower is better. All columns exclude round one.

| Cap | Version | Misses learning | Misses fixed | Skips learning | Skips fixed | Brier updated | Brier original |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | Original | 285,295 | 206,508 | 6,347 | 5,484 | 0.07554 | 0.12826 |
| 10 | Revised | 277,894 | 194,395 | 3,566 | 2,728 | 0.07277 | 0.12668 |
| 100 | Original | 277,847 | 181,463 | 4,483 | 2,134 | 0.07907 | 0.12872 |
| 100 | Revised | 275,612 | 174,945 | 4,059 | 1,886 | 0.07621 | 0.12715 |
| Full | Original | 276,448 | 180,285 | 4,491 | 2,134 | 0.07914 | 0.12875 |
| Full | Revised | 274,422 | 173,477 | 3,976 | 1,849 | 0.07623 | 0.12725 |

## What changed after the editorial review?

These differences subtract the original run from the revised run. Distance is in words per reader and joint success is a count of boards. A different clue can change which answers qualify, which grids are built and which stories rank inside a cap. The pool column counts dates where the list of selected stories changed.

| Cap | Changed pools | Learning distance Δ | Fixed distance Δ | Joint learning Δ | Joint fixed Δ |
| --- | ---: | ---: | ---: | ---: | ---: |
| 10 | 3 | -0.04843 | -0.02439 | +2,383 | +559 |
| 100 | 1 | -0.02641 | +0.02005 | +1,999 | +541 |
| Full | 0 | -0.02718 | +0.01769 | +1,791 | +520 |

## Reading coverage and work across all five rounds

Across the three budgets, the revised run covered **30,000 five-day trials** and **150,000 paired decisions**. The readers made 5,923,575 attempts in 742,206 plays. The original run is counted separately.

Articles, body words and eligible answers count each date once. Everyone reads the selected headlines. Each specialist gets full text only in their field. Puzzles count distinct dated choices across both creators. Sets count distinct groups of eight answers regardless of clues or placement. Identical decisions share three plays. Different decisions require six. Attempts count only the guesses actually made.

| Cap | Version | Articles | Body words | Answers | Puzzles | Sets | Plays | Attempts |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | Original | 400 | 106,475 | 585 | 10,648 | 8,899 | 235,005 | 1,871,843 |
| 10 | Revised | 400 | 106,464 | 585 | 11,105 | 9,273 | 234,957 | 1,875,294 |
| 100 | Original | 2,468 | 676,058 | 1,629 | 16,624 | 14,180 | 252,003 | 2,010,754 |
| 100 | Revised | 2,468 | 676,175 | 1,630 | 17,706 | 14,944 | 253,650 | 2,024,296 |
| Full | Original | 3,178 | 884,630 | 1,629 | 16,700 | 14,193 | 251,892 | 2,009,860 |
| Full | Revised | 3,178 | 884,630 | 1,630 | 17,755 | 15,000 | 253,599 | 2,023,985 |

The same dates, readers and often the same puzzles recur. Each version samples up to 16 layouts per decision, alternates the two blocks and changes the grid search seed every 25 visits to a block. These are repeated trials on ten dates. They cannot establish a human solve rate or performance on unseen news. Coverage changes both puzzle creation and reading. The [fixed-board study](reading_study.md) examines reading separately. The five-round assignment starts from fresh counts.

## Reproduce and inspect

The [original record](scale_baseline.json) and [revised record](scale_revised.json) include the full summaries, per-day counts, engine identities and exact bundle digests. For each run, `records_digest` hashes the ordered 32-byte digests of all full journal records. The content digest excludes archive identifiers because archive metadata includes run times.

- At the revision that saved the original record, repeat the [registered schedule](scale.md) and run `python -B -m tools.scale_report baseline --check`. This requires the completed private journal. The tool reads it under the worker lock and recomputes every aggregate.
- In the released checkout run `python -B -m tools.scale_report revised --check`. This uses the three [portable indexes](storage.md) and the saved original record. It checks archive identities, every header, the paired score totals and selected full replays. Full journal statistics such as answer-set counts come from the verified export.
