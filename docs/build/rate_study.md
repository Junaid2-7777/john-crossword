# Which learned rates change a score?

Across **40,000 decisions** after the first update, mean distance from five or six solves was 0.79351 words per reader with the initial rates and 0.29941 with all five learned rates. The change was **-0.49410**. All three readers reached the target together on 3,204 fixed boards and 15,694 learning boards.

Learning changed the puzzle on 34,598 decisions. The readers’ total distance fell on 24,747, stayed the same on 12,437 and rose on 2,816. Different puzzles can still tie.

## What each rate contributed

A score of five or six has distance zero. Four or seven has distance one. Each column shows the change in words per reader. **Negative is closer. Positive is farther away.**

- **Add alone** starts with the fixed creator and switches on only this rate.
- **Remove from all** starts with the learner and switches this rate off. A positive result means removing it made scores worse.
- **Average when added** measures the effect of switching this rate on across all 120 orders. Each order counts equally.

| Switch value · Rate | Add alone | Remove from all | Average when added |
| --- | ---: | ---: | ---: |
| 1 · Full text, direct | -0.07160 | +0.02098 | -0.03963 |
| 2 · Full text, indirect | -0.12812 | +0.03694 | -0.07027 |
| 4 · Headline, strong | -0.47996 | +0.29754 | -0.37079 |
| 8 · Headline, low | +0.01206 | +0.04843 | +0.00613 |
| 16 · Headline, partial | -0.05963 | -0.00384 | -0.01954 |

The five averages are [Shapley values](https://doi.org/10.1515/9781400881970-018). Together they account for the entire change of -0.49410 words per reader. The integer totals agree exactly before rounding. A rate can have different effects depending on which others are already in use.

## Who moved closer?

These comparisons use all five learned rates against all five initial rates. The two target columns count scores of five or six for that reader.

| Reader | Pairs | Fixed | Learned | Δ | Target fixed | Target learned | Closer | Tied | Farther |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sports | 40,000 | 0.64895 | 0.18518 | -0.46377 | 18,174 | 32,965 | 17,544 | 20,455 | 2,001 |
| Entertainment | 40,000 | 0.59098 | 0.31110 | -0.27987 | 20,723 | 29,664 | 14,343 | 20,492 | 5,165 |
| Current affairs | 40,000 | 1.14060 | 0.40195 | -0.73865 | 8,785 | 25,058 | 23,086 | 14,887 | 2,027 |

On each date, the target columns count puzzles where all three readers hit the target. Closer, tied and farther compare the sum of their distances.

| News date | Pairs | Fixed | Learned | Δ | Target fixed | Target learned | Closer | Tied | Farther |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026-12-12 | 5,000 | 0.42393 | 0.42547 | +0.00153 | 435 | 634 | 1,208 | 2,690 | 1,102 |
| 2026-12-13 | 5,000 | 0.47593 | 0.40260 | -0.07333 | 1,305 | 1,665 | 794 | 4,042 | 164 |
| 2026-12-14 | 5,000 | 0.61967 | 0.39167 | -0.22800 | 84 | 729 | 2,479 | 2,143 | 378 |
| 2026-12-15 | 5,000 | 0.52347 | 0.27393 | -0.24953 | 983 | 2,071 | 2,510 | 1,847 | 643 |
| 2026-12-17 | 5,000 | 1.05267 | 0.35893 | -0.69373 | 4 | 718 | 4,270 | 654 | 76 |
| 2026-12-18 | 5,000 | 1.14813 | 0.18567 | -0.96247 | 50 | 3,155 | 4,618 | 309 | 73 |
| 2026-12-19 | 5,000 | 1.13747 | 0.20627 | -0.93120 | 170 | 3,114 | 4,484 | 362 | 154 |
| 2026-12-20 | 5,000 | 0.96680 | 0.15073 | -0.81607 | 173 | 3,608 | 4,384 | 390 | 226 |

### Average change when each rate was added

Every row uses all 120 orders for that reader or date. The first two rates use full text. The other three describe hints in the headlines.

| Reader or date | Direct | Indirect | Strong | Low | Partial |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sports | -0.06623 | -0.05280 | -0.34467 | +0.04284 | -0.04292 |
| Entertainment | -0.01176 | -0.00235 | -0.23356 | -0.03731 | +0.00511 |
| Current affairs | -0.04091 | -0.15565 | -0.53416 | +0.01287 | -0.02080 |
| 2026-12-12 | +0.03543 | -0.00228 | -0.05661 | -0.01960 | +0.04459 |
| 2026-12-13 | +0.00219 | -0.02159 | -0.05664 | +0.00713 | -0.00442 |
| 2026-12-14 | -0.03195 | -0.02625 | -0.21451 | +0.05365 | -0.00894 |
| 2026-12-15 | -0.03321 | -0.02800 | -0.22457 | +0.03162 | +0.00463 |
| 2026-12-17 | -0.05121 | -0.01905 | -0.60903 | +0.01735 | -0.03179 |
| 2026-12-18 | -0.08943 | -0.12082 | -0.70935 | -0.00437 | -0.03850 |
| 2026-12-19 | -0.07017 | -0.18729 | -0.60268 | +0.00982 | -0.08087 |
| 2026-12-20 | -0.07872 | -0.15686 | -0.49296 | -0.04653 | -0.04100 |

## All 32 settings

A 1 uses the learned rate. Read the binary digits from **right to left** in the order of the five switches above. For example, 5 (`00101`) uses the direct full-text rate and the strong headline rate. Setting 0 is fixed and 31 uses all five learned rates.

Each row covers 40,000 decisions and 120,000 reader scores. Below, in range and above count individual scores. Joint counts puzzles where all three landed in range. Skips count unplayed clues. Changes in distance and puzzle choice are relative to setting 0.

| Setting | Distance | Δ | Below | In range | Above | Joint | Skips | Changed | Closer | Tied | Farther |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 · `00000` | 0.79351 | 0.00000 | 4,824 | 47,682 | 67,494 | 3,204 | 1,897 | 0 | 0 | 40,000 | 0 |
| 1 · `00001` | 0.72191 | -0.07160 | 5,613 | 52,819 | 61,568 | 3,392 | 2,201 | 12,591 | 6,096 | 31,515 | 2,389 |
| 2 · `00010` | 0.66538 | -0.12812 | 5,120 | 55,735 | 59,145 | 5,554 | 1,768 | 15,160 | 8,378 | 29,594 | 2,028 |
| 3 · `00011` | 0.61111 | -0.18240 | 5,682 | 59,693 | 54,625 | 6,041 | 2,179 | 18,303 | 11,416 | 26,469 | 2,115 |
| 4 · `00100` | 0.31355 | -0.47996 | 8,026 | 85,635 | 26,339 | 13,968 | 2,128 | 33,457 | 24,831 | 13,224 | 1,945 |
| 5 · `00101` | 0.29923 | -0.49428 | 11,782 | 87,692 | 20,526 | 14,322 | 3,530 | 33,938 | 25,198 | 12,772 | 2,030 |
| 6 · `00110` | 0.28606 | -0.50745 | 12,523 | 88,386 | 19,091 | 15,323 | 2,881 | 35,511 | 26,024 | 11,711 | 2,265 |
| 7 · `00111` | 0.29620 | -0.49731 | 16,562 | 87,709 | 15,729 | 14,494 | 3,986 | 35,909 | 25,555 | 11,698 | 2,747 |
| 8 · `01000` | 0.80557 | +0.01206 | 4,800 | 46,419 | 68,781 | 3,109 | 1,840 | 5,724 | 1,489 | 36,287 | 2,224 |
| 9 · `01001` | 0.72736 | -0.06615 | 5,157 | 51,228 | 63,615 | 3,382 | 2,044 | 11,617 | 5,655 | 31,830 | 2,515 |
| 10 · `01010` | 0.69452 | -0.09899 | 4,954 | 53,463 | 61,583 | 4,822 | 1,831 | 15,684 | 7,408 | 29,789 | 2,803 |
| 11 · `01011` | 0.64205 | -0.15146 | 5,376 | 56,573 | 58,051 | 4,979 | 2,214 | 17,382 | 9,987 | 27,457 | 2,556 |
| 12 · `01100` | 0.37548 | -0.41803 | 6,477 | 78,594 | 34,929 | 11,106 | 1,991 | 31,329 | 22,181 | 15,626 | 2,193 |
| 13 · `01101` | 0.33303 | -0.46048 | 8,806 | 83,604 | 27,590 | 13,236 | 2,814 | 31,976 | 23,196 | 14,632 | 2,172 |
| 14 · `01110` | 0.31231 | -0.48120 | 8,664 | 85,195 | 26,141 | 14,634 | 2,396 | 33,582 | 24,146 | 13,638 | 2,216 |
| 15 · `01111` | 0.29557 | -0.49794 | 10,492 | 87,375 | 22,133 | 15,423 | 3,047 | 34,014 | 24,675 | 13,040 | 2,285 |
| 16 · `10000` | 0.73388 | -0.05963 | 6,296 | 52,301 | 61,403 | 3,585 | 2,715 | 11,773 | 5,500 | 31,908 | 2,592 |
| 17 · `10001` | 0.66712 | -0.12638 | 6,866 | 57,433 | 55,701 | 4,050 | 3,129 | 18,472 | 9,653 | 27,022 | 3,325 |
| 18 · `10010` | 0.62764 | -0.16587 | 10,962 | 59,804 | 49,234 | 6,013 | 5,028 | 20,685 | 11,325 | 25,158 | 3,517 |
| 19 · `10011` | 0.57162 | -0.22189 | 8,933 | 64,035 | 47,032 | 6,837 | 4,147 | 22,713 | 13,938 | 22,830 | 3,232 |
| 20 · `10100` | 0.32873 | -0.46477 | 10,313 | 84,737 | 24,950 | 13,591 | 3,209 | 34,036 | 24,358 | 13,098 | 2,544 |
| 21 · `10101` | 0.32386 | -0.46965 | 13,940 | 85,251 | 20,809 | 13,693 | 4,600 | 34,822 | 24,799 | 12,234 | 2,967 |
| 22 · `10110` | 0.31595 | -0.47756 | 15,555 | 86,277 | 18,168 | 14,207 | 4,470 | 35,870 | 25,242 | 11,674 | 3,084 |
| 23 · `10111` | 0.34784 | -0.44567 | 20,946 | 84,190 | 14,864 | 12,897 | 6,964 | 36,297 | 24,456 | 11,327 | 4,217 |
| 24 · `11000` | 0.74614 | -0.04737 | 6,091 | 51,004 | 62,905 | 3,305 | 2,381 | 13,255 | 5,591 | 31,017 | 3,392 |
| 25 · `11001` | 0.68786 | -0.10565 | 6,112 | 54,986 | 58,902 | 3,903 | 2,538 | 16,266 | 8,113 | 28,668 | 3,219 |
| 26 · `11010` | 0.65185 | -0.14166 | 9,676 | 57,663 | 52,661 | 5,290 | 4,341 | 20,031 | 10,238 | 26,051 | 3,711 |
| 27 · `11011` | 0.59695 | -0.19656 | 7,937 | 61,269 | 50,794 | 6,034 | 3,727 | 20,995 | 12,343 | 24,475 | 3,182 |
| 28 · `11100` | 0.36943 | -0.42408 | 7,896 | 79,573 | 32,531 | 11,455 | 2,551 | 31,757 | 22,374 | 15,187 | 2,439 |
| 29 · `11101` | 0.33635 | -0.45716 | 9,977 | 83,456 | 26,567 | 13,145 | 3,641 | 32,689 | 23,505 | 13,883 | 2,612 |
| 30 · `11110` | 0.32038 | -0.47313 | 10,743 | 85,001 | 24,256 | 14,524 | 3,475 | 34,135 | 24,120 | 13,104 | 2,776 |
| 31 · `11111` | 0.29941 | -0.49410 | 12,238 | 87,687 | 20,075 | 15,694 | 4,058 | 34,598 | 24,747 | 12,437 | 2,816 |

## What was replayed?

The [plan](rate_plan.md) uses the 10,000 five-day trials from the full-reading practice archive. Each starts from the initial rates. Round one establishes the history. On rounds two through five the creator evaluated **1,280,000 settings** in total. Each decision kept the same sample of layouts and varied only which earlier counts the creator used. The original learner alone supplied the history for the following day.

When several settings chose the same puzzle within one decision, they shared its three plays. The table counts executed reader sessions and guesses. Replays check the original record. Only a different puzzle required another set of plays.

| Work | Plays | Attempts |
| --- | ---: | ---: |
| Original pairs, including round one | 253,794 | 2,025,555 |
| Additional choices | 538,224 | 4,285,988 |
| Total | 792,018 | 6,311,543 |

One switch can change the answers, clues and crossings together. Its share describes selection on the saved histories. A creator trained from scratch with fewer rates could have followed a different path. The trials reuse the same ten practice dates and the same readers. They cannot predict human performance or establish an effect on fresh news.

## Inspect and reproduce

Open **Runs**, choose the full-reading reference, then open **Learning → Try the rates** on a decision after round one. The [study totals](rate_study.json) and [score records](rate_scores.jsonl.gz) preserve the aggregate and individual results.

Run `python -B -m tools.rate_study --check` to check the saved results. The full replay takes considerably longer. Run `python -B -m tools.rate_study --check --replay`.

- Source run `ref-practice-full-10000`
- Uncompressed score records SHA-256 `db74072ad1a50818ce1c2a64d744e560631d84c6cbb76fa461f895ed69e1f688`
- Report body SHA-256 `3d844ea42b4a14181e93fbcbfc344afa195f75eb853cbe9dff3bee1f6bdcad5b`
