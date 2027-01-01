# How much did each update change the scores?

With the initial rates, the readers averaged **0.866667 words** outside the target of five or six correct entries. After 5 updates the average was **0.210664**. The change was **-0.656003** words per reader. A negative change means closer to the target.

Each of the **151,200 schedules** kept one test date out of training. We scored that same date before training and after each update on a different date. Each test date occurs 15,120 times at every step. Each reader’s permitted text and the creator’s puzzle options stayed fixed for that date.

## What happened at each step?

Each row covers 453,600 reader scores. Scores of four and seven cost one word each. **Joint** counts puzzles where all three readers scored five or six. Below, in range and above count individual scores. Untried counts entries left after a stop.

| Updates | Distance | Joint | Below | In range | Above | Untried | Changed | Closer | Tied | Worse |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0.866667 | 0 | 15,120 | 151,200 | 287,280 | 0 | — | — | — | — |
| 1 | 0.237037 | 68,880 | 21,840 | 347,760 | 84,000 | 1,680 | 119,280 | 99,120 | 48,720 | 3,360 |
| 2 | 0.210648 | 74,550 | 26,880 | 359,730 | 66,990 | 3,360 | 53,760 | 14,910 | 128,730 | 7,560 |
| 3 | 0.208796 | 75,300 | 31,440 | 359,340 | 62,820 | 3,420 | 32,400 | 5,640 | 140,730 | 4,830 |
| 4 | 0.210384 | 75,935 | 37,275 | 358,730 | 57,595 | 4,810 | 23,285 | 2,980 | 144,480 | 3,740 |
| 5 | 0.210664 | 76,938 | 41,808 | 359,011 | 52,781 | 6,438 | 19,043 | 2,688 | 145,657 | 2,855 |

The last four columns compare with the previous step on the same schedule. Changed counts schedules where the puzzle changed. Closer, tied and worse compare total distance across the three readers. A new puzzle can still tie. At zero updates there is no previous choice.

## Does training order matter?

We grouped schedules with the same test date and the same set of 5 training dates. In each of the **1,260 groups** we compared the final outcome across all 120 orders of those dates. A group counts once if any orders differ on that measure.

| What changed | Groups | Share |
| --- | ---: | ---: |
| Chosen puzzle | 618 | 49.05% |
| Three scores | 554 | 43.97% |
| All three in range | 131 | 10.40% |

Within each group, subtract the smallest mean distance from the largest. These ranges averaged **0.087302** words per reader. The largest range was **1.000000**. Changing date order can change the puzzles seen during training and therefore the feedback available for later choices.

## Which test dates moved closer?

From zero to 5 updates, mean distance fell on 7 of the 10 dates, stayed unchanged on 1 and rose on 2. Each numbered column gives mean distance after that many updates. Δ compares the final column with zero updates.

| Test date | 0 | 1 | 2 | 3 | 4 | 5 | Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026-12-11 | 1.333333 | 0.259259 | 0.268519 | 0.294312 | 0.304674 | 0.294180 | -1.039153 |
| 2026-12-12 | 0.333333 | 0.111111 | 0.032407 | 0.005952 | 0.002094 | 0.000044 | -0.333289 |
| 2026-12-13 | 0.333333 | 0.370370 | 0.333333 | 0.333333 | 0.333333 | 0.333333 | 0.000000 |
| 2026-12-14 | 0.666667 | 0.666667 | 0.689815 | 0.675265 | 0.673611 | 0.673038 | +0.006371 |
| 2026-12-15 | 0.333333 | 0.370370 | 0.375000 | 0.400132 | 0.427028 | 0.453924 | +0.120591 |
| 2026-12-16 | 1.333333 | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0.000000 | -1.333333 |
| 2026-12-17 | 0.666667 | 0.370370 | 0.342593 | 0.333333 | 0.333333 | 0.333333 | -0.333333 |
| 2026-12-18 | 2.000000 | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0.000000 | -2.000000 |
| 2026-12-19 | 1.333333 | 0.222222 | 0.004630 | 0.001323 | 0.000220 | 0.000044 | -1.333289 |
| 2026-12-20 | 0.333333 | 0.000000 | 0.060185 | 0.044312 | 0.029541 | 0.018739 | -0.314594 |

<details>
<summary>All score and change counts by test date</summary>

| Date · updates | Distance | Joint | Below | In range | Above | Untried | Changed | Closer | Tied | Worse |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026-12-11 · 0 | 1.333333 | 0 | 0 | 0 | 45,360 | 0 | — | — | — | — |
| 2026-12-11 · 1 | 0.259259 | 3,360 | 0 | 33,600 | 11,760 | 0 | 15,120 | 15,120 | 0 | 0 |
| 2026-12-11 · 2 | 0.268519 | 2,940 | 1,470 | 33,180 | 10,710 | 0 | 11,970 | 2,730 | 9,240 | 3,150 |
| 2026-12-11 · 3 | 0.294312 | 1,980 | 3,240 | 32,010 | 10,110 | 0 | 7,800 | 1,470 | 11,010 | 2,640 |
| 2026-12-11 · 4 | 0.304674 | 1,745 | 5,575 | 31,540 | 8,245 | 0 | 6,115 | 1,090 | 12,470 | 1,560 |
| 2026-12-11 · 5 | 0.294180 | 2,166 | 7,685 | 32,016 | 5,659 | 0 | 5,397 | 1,272 | 13,007 | 841 |
| 2026-12-12 · 0 | 0.333333 | 0 | 0 | 30,240 | 15,120 | 0 | — | — | — | — |
| 2026-12-12 · 1 | 0.111111 | 10,080 | 1,680 | 40,320 | 3,360 | 0 | 11,760 | 10,080 | 5,040 | 0 |
| 2026-12-12 · 2 | 0.032407 | 13,650 | 630 | 43,890 | 840 | 0 | 4,200 | 3,570 | 11,550 | 0 |
| 2026-12-12 · 3 | 0.005952 | 14,850 | 270 | 45,090 | 0 | 0 | 1,530 | 1,290 | 13,740 | 90 |
| 2026-12-12 · 4 | 0.002094 | 15,025 | 95 | 45,265 | 0 | 0 | 315 | 225 | 14,845 | 50 |
| 2026-12-12 · 5 | 0.000044 | 15,118 | 2 | 45,358 | 0 | 0 | 97 | 95 | 15,023 | 2 |
| 2026-12-13 · 0 | 0.333333 | 0 | 15,120 | 30,240 | 0 | 0 | — | — | — | — |
| 2026-12-13 · 1 | 0.370370 | 0 | 16,800 | 28,560 | 0 | 0 | 1,680 | 0 | 13,440 | 1,680 |
| 2026-12-13 · 2 | 0.333333 | 0 | 15,120 | 30,240 | 0 | 0 | 1,680 | 1,680 | 13,440 | 0 |
| 2026-12-13 · 3 | 0.333333 | 0 | 15,120 | 30,240 | 0 | 0 | 0 | 0 | 15,120 | 0 |
| 2026-12-13 · 4 | 0.333333 | 0 | 15,120 | 30,240 | 0 | 0 | 0 | 0 | 15,120 | 0 |
| 2026-12-13 · 5 | 0.333333 | 0 | 15,120 | 30,240 | 0 | 0 | 0 | 0 | 15,120 | 0 |
| 2026-12-14 · 0 | 0.666667 | 0 | 0 | 15,120 | 30,240 | 0 | — | — | — | — |
| 2026-12-14 · 1 | 0.666667 | 0 | 0 | 15,120 | 30,240 | 0 | 13,440 | 0 | 15,120 | 0 |
| 2026-12-14 · 2 | 0.689815 | 0 | 2,730 | 15,330 | 27,300 | 1,260 | 9,450 | 0 | 14,070 | 1,050 |
| 2026-12-14 · 3 | 0.675265 | 0 | 4,470 | 15,120 | 25,770 | 390 | 5,880 | 810 | 14,160 | 150 |
| 2026-12-14 · 4 | 0.673611 | 35 | 6,455 | 15,365 | 23,540 | 560 | 4,735 | 205 | 14,750 | 165 |
| 2026-12-14 · 5 | 0.673038 | 26 | 7,169 | 15,799 | 22,392 | 968 | 4,660 | 239 | 14,673 | 208 |
| 2026-12-15 · 0 | 0.333333 | 0 | 0 | 30,240 | 15,120 | 0 | — | — | — | — |
| 2026-12-15 · 1 | 0.370370 | 0 | 3,360 | 28,560 | 13,440 | 1,680 | 1,680 | 0 | 13,440 | 1,680 |
| 2026-12-15 · 2 | 0.375000 | 0 | 3,780 | 28,350 | 13,230 | 1,890 | 1,050 | 420 | 14,070 | 630 |
| 2026-12-15 · 3 | 0.400132 | 0 | 6,060 | 27,210 | 12,090 | 3,030 | 1,440 | 150 | 13,680 | 1,290 |
| 2026-12-15 · 4 | 0.427028 | 0 | 8,500 | 25,990 | 10,870 | 4,250 | 1,920 | 350 | 13,200 | 1,570 |
| 2026-12-15 · 5 | 0.453924 | 0 | 10,940 | 24,770 | 9,650 | 5,470 | 1,940 | 360 | 13,180 | 1,580 |
| 2026-12-16 · 0 | 1.333333 | 0 | 0 | 0 | 45,360 | 0 | — | — | — | — |
| 2026-12-16 · 1 | 0.000000 | 15,120 | 0 | 45,360 | 0 | 0 | 15,120 | 15,120 | 0 | 0 |
| 2026-12-16 · 2 | 0.000000 | 15,120 | 0 | 45,360 | 0 | 0 | 5,250 | 0 | 15,120 | 0 |
| 2026-12-16 · 3 | 0.000000 | 15,120 | 0 | 45,360 | 0 | 0 | 6,240 | 0 | 15,120 | 0 |
| 2026-12-16 · 4 | 0.000000 | 15,120 | 0 | 45,360 | 0 | 0 | 4,470 | 0 | 15,120 | 0 |
| 2026-12-16 · 5 | 0.000000 | 15,120 | 0 | 45,360 | 0 | 0 | 3,551 | 0 | 15,120 | 0 |
| 2026-12-17 · 0 | 0.666667 | 0 | 0 | 15,120 | 30,240 | 0 | — | — | — | — |
| 2026-12-17 · 1 | 0.370370 | 0 | 0 | 28,560 | 16,800 | 0 | 15,120 | 13,440 | 1,680 | 0 |
| 2026-12-17 · 2 | 0.342593 | 0 | 840 | 29,820 | 14,700 | 210 | 5,670 | 1,470 | 13,440 | 210 |
| 2026-12-17 · 3 | 0.333333 | 0 | 330 | 30,240 | 14,790 | 0 | 1,020 | 420 | 14,700 | 0 |
| 2026-12-17 · 4 | 0.333333 | 0 | 190 | 30,240 | 14,930 | 0 | 320 | 0 | 15,120 | 0 |
| 2026-12-17 · 5 | 0.333333 | 0 | 42 | 30,240 | 15,078 | 0 | 184 | 0 | 15,120 | 0 |
| 2026-12-18 · 0 | 2.000000 | 0 | 0 | 0 | 45,360 | 0 | — | — | — | — |
| 2026-12-18 · 1 | 0.000000 | 15,120 | 0 | 45,360 | 0 | 0 | 15,120 | 15,120 | 0 | 0 |
| 2026-12-18 · 2 | 0.000000 | 15,120 | 0 | 45,360 | 0 | 0 | 840 | 0 | 15,120 | 0 |
| 2026-12-18 · 3 | 0.000000 | 15,120 | 0 | 45,360 | 0 | 0 | 1,230 | 0 | 15,120 | 0 |
| 2026-12-18 · 4 | 0.000000 | 15,120 | 0 | 45,360 | 0 | 0 | 850 | 0 | 15,120 | 0 |
| 2026-12-18 · 5 | 0.000000 | 15,120 | 0 | 45,360 | 0 | 0 | 311 | 0 | 15,120 | 0 |
| 2026-12-19 · 0 | 1.333333 | 0 | 0 | 0 | 45,360 | 0 | — | — | — | — |
| 2026-12-19 · 1 | 0.222222 | 10,080 | 0 | 36,960 | 8,400 | 0 | 15,120 | 15,120 | 0 | 0 |
| 2026-12-19 · 2 | 0.004630 | 14,910 | 0 | 45,150 | 210 | 0 | 10,920 | 5,040 | 9,870 | 210 |
| 2026-12-19 · 3 | 0.001323 | 15,060 | 0 | 45,300 | 60 | 0 | 4,230 | 210 | 14,850 | 60 |
| 2026-12-19 · 4 | 0.000220 | 15,110 | 0 | 45,350 | 10 | 0 | 2,330 | 60 | 15,050 | 10 |
| 2026-12-19 · 5 | 0.000044 | 15,118 | 0 | 45,358 | 2 | 0 | 1,179 | 10 | 15,108 | 2 |
| 2026-12-20 · 0 | 0.333333 | 0 | 0 | 30,240 | 15,120 | 0 | — | — | — | — |
| 2026-12-20 · 1 | 0.000000 | 15,120 | 0 | 45,360 | 0 | 0 | 15,120 | 15,120 | 0 | 0 |
| 2026-12-20 · 2 | 0.060185 | 12,810 | 2,310 | 43,050 | 0 | 0 | 2,730 | 0 | 12,810 | 2,310 |
| 2026-12-20 · 3 | 0.044312 | 13,170 | 1,950 | 43,410 | 0 | 0 | 3,030 | 1,290 | 13,230 | 600 |
| 2026-12-20 · 4 | 0.029541 | 13,780 | 1,340 | 44,020 | 0 | 0 | 2,230 | 1,050 | 13,685 | 385 |
| 2026-12-20 · 5 | 0.018739 | 14,270 | 850 | 44,510 | 0 | 0 | 1,724 | 712 | 14,186 | 222 |

</details>

## How did each reader fare?

At each step, the three readers faced the same puzzle on each of the 151,200 schedules. In range counts one reader’s successes. Closer, tied and worse compare that reader’s distance alone.

| Reader · updates | Distance | Below | In range | Above | Untried | Changed | Closer | Tied | Worse |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sports · 0 | 0.800000 | 0 | 45,360 | 105,840 | 0 | — | — | — | — |
| Sports · 1 | 0.266667 | 1,680 | 110,880 | 38,640 | 1,680 | 119,280 | 65,520 | 85,680 | 0 |
| Sports · 2 | 0.195833 | 2,100 | 121,590 | 27,510 | 2,100 | 53,760 | 10,920 | 140,070 | 210 |
| Sports · 3 | 0.173214 | 3,030 | 125,010 | 23,160 | 3,030 | 32,400 | 4,470 | 145,680 | 1,050 |
| Sports · 4 | 0.159854 | 4,250 | 127,030 | 19,920 | 4,250 | 23,285 | 3,165 | 146,890 | 1,145 |
| Sports · 5 | 0.154788 | 5,470 | 127,796 | 17,934 | 5,470 | 19,043 | 2,344 | 147,278 | 1,578 |
| Entertainment · 0 | 0.600000 | 15,120 | 75,600 | 60,480 | 0 | — | — | — | — |
| Entertainment · 1 | 0.144444 | 18,480 | 129,360 | 3,360 | 0 | 119,280 | 57,120 | 90,720 | 3,360 |
| Entertainment · 2 | 0.158333 | 22,680 | 128,520 | 0 | 1,260 | 53,760 | 4,830 | 140,700 | 5,670 |
| Entertainment · 3 | 0.177579 | 26,460 | 124,740 | 0 | 390 | 32,400 | 2,760 | 142,260 | 6,180 |
| Entertainment · 4 | 0.213261 | 31,685 | 119,515 | 0 | 560 | 23,285 | 2,220 | 141,490 | 7,490 |
| Entertainment · 5 | 0.241111 | 35,488 | 115,712 | 0 | 968 | 19,043 | 2,890 | 141,476 | 6,834 |
| Current affairs · 0 | 1.200000 | 0 | 30,240 | 120,960 | 0 | — | — | — | — |
| Current affairs · 1 | 0.300000 | 1,680 | 107,520 | 42,000 | 0 | 119,280 | 85,680 | 63,840 | 1,680 |
| Current affairs · 2 | 0.277778 | 2,100 | 109,620 | 39,480 | 0 | 53,760 | 11,550 | 130,200 | 9,450 |
| Current affairs · 3 | 0.275595 | 1,950 | 109,590 | 39,660 | 0 | 32,400 | 5,220 | 141,090 | 4,890 |
| Current affairs · 4 | 0.258036 | 1,340 | 112,185 | 37,675 | 0 | 23,285 | 4,770 | 144,310 | 2,120 |
| Current affairs · 5 | 0.236091 | 850 | 115,503 | 34,847 | 0 | 19,043 | 4,331 | 145,856 | 1,013 |

## What the counts represent

The [plan](sequence_plan.md) uses all 30,240 ordered training sequences and every remaining date as a test. The 907,200 scored positions share 187,300 distinct combinations of a training prefix and a test date. We weighted each by its number of legal continuations and checked the counts for every pair of successive choices against a separate enumeration of complete schedules.

The engine used 78 distinct dated puzzles, 234 reader plays and 1,868 attempts. Identical puzzles share their results. Test scores never update that schedule’s creator.

The dates can be out of calendar order. All comparisons reuse the same practice news and one fixed search per date. This limits conclusions about new dates and human readers. The [ten-day comparison](ten_day.md) follows calendar order. The [formal evaluation](release.md) uses separate dates.

## Reproduce offline

Run `python -B -m tools.sequence_study --check` to recount the [saved choices](sequence_table.jsonl.gz) and compare the [tables](sequence_study.json). Run `python -B -m tools.sequence_study --check --replay` to repeat the selection, reader play and updates.

Uncompressed table SHA-256 `7b9cec8307cb20969afea7beb8abf2325653bc1b449417eec7e5453fe37cc5e2`
