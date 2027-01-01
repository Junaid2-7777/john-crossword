# Three practice runs on ten news dates

With the registered creator and full coverage, all three readers solved five or six entries on **15,694 of 40,000** learning puzzles (39.23%) and **3,204** fixed puzzles (8.01%). Mean distance outside that range was **0.29941** and **0.79351** words per reader, respectively.

- [A · Original](https://github.com/Junaid2-7777/john-crossword/commit/2fc2c53) records the first [practice schedule](scale.md).
- [B · Wording](https://github.com/Junaid2-7777/john-crossword/commit/b32e5ec) changes [clue writing](wording_review.md) on the original editions.
- [C · Registered](https://github.com/Junaid2-7777/john-crossword/commit/7394453) changes [subject access](subject_review.md), [sports score wording](score_phrases.md) and the [spare grid search](edition.md#when-good-grids-leave-no-usable-clues).

## After the first update

Each row covers 10,000 five-day trials at one cap per topic. Each draw considers up to 16 retained layouts. Formal training considers the whole retained pool. The creators start alike. The fixed creator keeps the initial probabilities, and the learning creator updates after each puzzle. Excluding the identical first choices leaves 40,000 pairs in rounds 2–5. Four or seven solves is one word outside the target. Δ is learning minus fixed, in words per reader. A negative value favours learning. Joint success requires all three readers in range on one puzzle.

| Cap | Run | Learning | Fixed | Δ distance | Joint learning | Joint fixed |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 10 | A | 0.36852 | 0.78601 | -0.41749 | 30.03% | 6.41% |
| 10 | B | 0.32008 | 0.76162 | -0.44153 | 35.99% | 7.81% |
| 10 | C | 0.30213 | 0.76196 | -0.45982 | 39.22% | 12.44% |
| 100 | A | 0.34615 | 0.78134 | -0.43519 | 30.06% | 6.02% |
| 100 | B | 0.31974 | 0.80139 | -0.48165 | 35.05% | 7.37% |
| 100 | C | 0.30199 | 0.79019 | -0.48820 | 39.36% | 8.13% |
| Full | A | 0.34874 | 0.78903 | -0.44029 | 29.94% | 5.87% |
| Full | B | 0.32157 | 0.80673 | -0.48516 | 34.41% | 7.17% |
| Full | C | 0.29941 | 0.79351 | -0.49410 | 39.23% | 8.01% |

## How C differed from A and B

Each row subtracts an earlier run from C. Joint changes are percentage points. The Lists column counts dates where the ordered article IDs changed. A different topic can reorder reports even when the same IDs remain. In the [subject review](subject_review.md), B and C used the same index captures and shared 3,176 reports. Of these, 27 changed topic. Two duplicate groups had different representatives. These comparisons combine changes to reader access, the clues and the grids available to each creator.

| Cap | Change | Lists | Learning Δ | Fixed Δ | Joint learning Δ | Joint fixed Δ |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 10 | C − A | 8 | -0.06638 | -0.02405 | +9.18 | +6.02 |
| 10 | C − B | 7 | -0.01795 | +0.00034 | +3.23 | +4.62 |
| 100 | C − A | 10 | -0.04416 | +0.00885 | +9.31 | +2.12 |
| 100 | C − B | 10 | -0.01775 | -0.01120 | +4.31 | +0.77 |
| Full | C − A | 10 | -0.04933 | +0.00448 | +9.30 | +2.14 |
| Full | C − B | 10 | -0.02216 | -0.01322 | +4.82 | +0.84 |

## The two date blocks

Learning starts fresh on 11 and 16 December 2026. Each block has 20,000 pairs after round one. The two date columns give learning minus fixed distance. The Changed column counts different puzzle choices. Closer, tied and farther compare total distance across the three readers in both blocks.

| Cap | Run | 12–15 Dec Δ | 17–20 Dec Δ | Changed | Closer | Tied | Farther |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | A | -0.11577 | -0.71922 | 28,335 | 21,435 | 16,882 | 1,683 |
| 10 | B | -0.09650 | -0.78657 | 28,319 | 21,297 | 17,153 | 1,550 |
| 10 | C | -0.08898 | -0.83067 | 30,316 | 22,050 | 16,234 | 1,716 |
| 100 | A | -0.09275 | -0.77763 | 34,001 | 23,442 | 13,460 | 3,098 |
| 100 | B | -0.12173 | -0.84157 | 34,550 | 24,706 | 12,531 | 2,763 |
| 100 | C | -0.12843 | -0.84797 | 34,652 | 24,627 | 12,424 | 2,949 |
| Full | A | -0.09717 | -0.78342 | 33,964 | 23,477 | 13,455 | 3,068 |
| Full | B | -0.12955 | -0.84077 | 34,533 | 24,750 | 12,534 | 2,716 |
| Full | C | -0.13733 | -0.85087 | 34,598 | 24,747 | 12,437 | 2,816 |

## Attempts and prediction error

Misses include blanks. Stopping early leaves skipped clues. Both Brier scores use **the same attempted entries on the learning creator’s puzzles** in rounds 2–5. They measure mean squared error with updated and initial probabilities. Lower is better.

| Cap | Run | Misses learning | Misses fixed | Skips learning | Skips fixed | Brier updated | Brier initial |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | A | 285,295 | 206,508 | 6,347 | 5,484 | 0.07554 | 0.12826 |
| 10 | B | 277,894 | 194,395 | 3,566 | 2,728 | 0.07277 | 0.12668 |
| 10 | C | 281,138 | 192,664 | 3,685 | 3,020 | 0.07145 | 0.12554 |
| 100 | A | 277,847 | 181,463 | 4,483 | 2,134 | 0.07907 | 0.12872 |
| 100 | B | 275,612 | 174,945 | 4,059 | 1,886 | 0.07621 | 0.12715 |
| 100 | C | 279,634 | 175,018 | 4,217 | 1,959 | 0.07222 | 0.12559 |
| Full | A | 276,448 | 180,285 | 4,491 | 2,134 | 0.07914 | 0.12875 |
| Full | B | 274,422 | 173,477 | 3,976 | 1,849 | 0.07623 | 0.12725 |
| Full | C | 278,693 | 173,029 | 4,058 | 1,897 | 0.07229 | 0.12570 |

## Inputs and work across all five rounds

The nine rows total **90,000 five-day trials**, **450,000 paired choices**, **2,229,804 reader plays** and **17,790,999 attempts** on **ten dates**. Within each row the inputs count each day once. Puzzles count distinct dated choices across both creators. Sets ignore clue wording and placement. Matching choices share three plays. Repeated trials reuse news and puzzles, limiting conclusions about other dates or human solvers.

| Cap | Run | Reports | Body words | Answers | Puzzles | Sets | Plays | Attempts |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | A | 400 | 106,475 | 585 | 10,648 | 8,899 | 235,005 | 1,871,843 |
| 10 | B | 400 | 106,464 | 585 | 11,105 | 9,273 | 234,957 | 1,875,294 |
| 10 | C | 400 | 106,443 | 591 | 12,341 | 10,207 | 240,948 | 1,922,732 |
| 100 | A | 2,468 | 676,058 | 1,629 | 16,624 | 14,180 | 252,003 | 2,010,754 |
| 100 | B | 2,468 | 676,175 | 1,630 | 17,706 | 14,944 | 253,650 | 2,024,296 |
| 100 | C | 2,482 | 679,947 | 1,628 | 17,884 | 15,109 | 253,956 | 2,026,680 |
| Full | A | 3,178 | 884,630 | 1,629 | 16,700 | 14,193 | 251,892 | 2,009,860 |
| Full | B | 3,178 | 884,630 | 1,630 | 17,755 | 15,000 | 253,599 | 2,023,985 |
| Full | C | 3,178 | 884,754 | 1,628 | 17,922 | 15,129 | 253,794 | 2,025,555 |

## Check the evidence

Run `python -B -m tools.scale_report registered --check` to check C’s three [indexes](storage.md), all paired scores and selected replays against the [C record](scale_registered.json). The comparison also checks the sealed reports for [A](scale_baseline.json) and [B](scale_revised.json). Full-journal statistics, including distinct sets, come from the verified exports. For the [earlier comparison](scale_results.md), follow the [historical schedules](scale.md). The same stateless reader code ran throughout. Formal training starts from fresh counts.
