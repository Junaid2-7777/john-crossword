# How much did clue order matter?

The target is five or six correct entries per reader. With the original order, learning put the readers **0.49410 words closer to the target** on average. With each of the 40,320 clue orders equally likely, learning put the readers **0.29553 words closer to the target** on average. Both comparisons use the same **40,000 pairs** from rounds two through five.

The [plan](order_plan.md) fixes the puzzle, reading list, evidence rules and miss limit for each play. Offering a clue later can give the reader an extra confirmed letter. That can change the proposed answer. Every order of the eight clues counts once, including every ordering of clues left untried after a stop.

## Distance outside five or six solves

A score of five or six costs zero words. Four or seven costs one word. Each reader and paired position has equal weight. Δ is learning minus fixed, in words per reader. Negative means closer. Played uses the original reader strategy. Uniform gives each order equal weight.

| Group | Pairs | Played fixed | Played learning | Δ played | Uniform fixed | Uniform learning | Δ uniform |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 40,000 | 0.79351 | 0.29941 | -0.49410 | 0.71822 | 0.42270 | -0.29553 |
| Sports | 40,000 | 0.64895 | 0.18518 | -0.46377 | 0.65378 | 0.38480 | -0.26899 |
| Entertainment | 40,000 | 0.59098 | 0.31110 | -0.27987 | 0.58268 | 0.50124 | -0.08145 |
| Current affairs | 40,000 | 1.14060 | 0.40195 | -0.73865 | 0.91820 | 0.38206 | -0.53614 |
| 2026-12-12 | 5,000 | 0.42393 | 0.42547 | +0.00153 | 0.49874 | 0.71241 | +0.21367 |
| 2026-12-13 | 5,000 | 0.47593 | 0.40260 | -0.07333 | 0.63783 | 0.57471 | -0.06312 |
| 2026-12-14 | 5,000 | 0.61967 | 0.39167 | -0.22800 | 0.53264 | 0.41546 | -0.11718 |
| 2026-12-15 | 5,000 | 0.52347 | 0.27393 | -0.24953 | 0.45453 | 0.34801 | -0.10652 |
| 2026-12-17 | 5,000 | 1.05267 | 0.35893 | -0.69373 | 0.89037 | 0.42288 | -0.46750 |
| 2026-12-18 | 5,000 | 1.14813 | 0.18567 | -0.96247 | 0.96384 | 0.28719 | -0.67665 |
| 2026-12-19 | 5,000 | 1.13747 | 0.20627 | -0.93120 | 1.03169 | 0.23364 | -0.79805 |
| 2026-12-20 | 5,000 | 0.96680 | 0.15073 | -0.81607 | 0.73614 | 0.38729 | -0.34885 |

## Could all three readers hit the target together?

Played counts boards where they did. Possible counts boards where each reader had at least one order that reached the target. Their orders can differ. Uniform uses the three individual chances of reaching the target on each board, multiplies them for independent orders, then averages over boards.

| News date | Played fixed | Played learning | Possible fixed | Possible learning | Uniform fixed | Uniform learning |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 3,204 | 15,694 | 13,804 | 22,593 | 12.591% | 34.966% |
| 2026-12-12 | 435 | 634 | 2,930 | 1,358 | 20.352% | 10.304% |
| 2026-12-13 | 1,305 | 1,665 | 2,326 | 2,724 | 22.627% | 27.945% |
| 2026-12-14 | 84 | 729 | 790 | 1,972 | 5.415% | 16.703% |
| 2026-12-15 | 983 | 2,071 | 3,515 | 3,383 | 28.941% | 40.326% |
| 2026-12-17 | 4 | 718 | 110 | 1,890 | 0.314% | 17.578% |
| 2026-12-18 | 50 | 3,155 | 793 | 3,822 | 3.865% | 55.782% |
| 2026-12-19 | 170 | 3,114 | 531 | 3,771 | 5.157% | 60.053% |
| 2026-12-20 | 173 | 3,608 | 2,809 | 3,673 | 14.058% | 51.038% |

## Which readers could reach the target?

Each reader’s puzzles fall into three groups. The target is impossible, depends on the order or is reached in every order. Within the impossible group, Max < 5 counts boards where even the best score falls short. Min > 6 counts boards where every score is too high.

| Reader · creator | No order | Max < 5 | Min > 6 | Some orders | Every order |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sports · fixed | 10,053 | 929 | 9,124 | 23,361 | 6,586 |
| Sports · learning | 3,334 | 1,768 | 1,566 | 24,186 | 12,480 |
| Entertainment · fixed | 11,894 | 3,295 | 8,599 | 11,379 | 16,727 |
| Entertainment · learning | 9,114 | 8,581 | 533 | 8,834 | 22,052 |
| Current affairs · fixed | 18,621 | 600 | 18,021 | 14,063 | 7,316 |
| Current affairs · learning | 8,270 | 1,882 | 6,388 | 11,842 | 19,888 |
| All · fixed | 40,568 | 4,824 | 35,744 | 48,803 | 30,629 |
| All · learning | 20,718 | 12,231 | 8,487 | 44,862 | 54,420 |

Each creator contributes 120,000 reader scores. Uniform columns give the expected number at each score, keeping the same weight per reader and puzzle.

| Solved | Played fixed | Played learning | Uniform fixed | Uniform learning |
| --- | ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 905.0 | 1,440.7 |
| 1 | 0 | 0 | 637.0 | 1,118.3 |
| 2 | 26 | 176 | 491.2 | 1,048.6 |
| 3 | 917 | 2,163 | 1,460.9 | 3,397.8 |
| 4 | 3,881 | 9,899 | 6,043.0 | 13,767.0 |
| 5 | 13,737 | 36,936 | 20,198.3 | 40,623.1 |
| 6 | 33,945 | 50,751 | 37,128.3 | 43,986.7 |
| 7 | 45,560 | 18,974 | 37,597.3 | 13,897.0 |
| 8 | 21,934 | 1,101 | 15,539.1 | 720.7 |

## Crossings and stops

Initial counts correct proposals with no letters confirmed. Later counts additional hits that become available in successive waves of correct crossings. Together they give the maximum. Gap counts the difference from actual hits. A higher score can overshoot six. A favourable order identified in hindsight may have been hard to find during play.

| Reader · creator | Initial | Later | Maximum | Actual | Gap | Stop | Early | Untried |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sports · fixed | 228,300 | 29,760 | 258,060 | 258,051 | 9 | 4.781% | 4.401% | 6,345.8 |
| Sports · learning | 211,228 | 18,930 | 230,158 | 230,152 | 6 | 7.477% | 6.677% | 9,111.4 |
| Entertainment · fixed | 221,464 | 23,907 | 245,371 | 245,363 | 8 | 1.715% | 1.518% | 1,762.6 |
| Entertainment · learning | 186,418 | 18,537 | 204,955 | 204,954 | 1 | 4.238% | 3.706% | 4,248.2 |
| Current affairs · fixed | 250,004 | 31,661 | 281,665 | 281,660 | 5 | 0.000% | 0.000% | 0.3 |
| Current affairs · learning | 217,432 | 24,720 | 242,152 | 242,143 | 9 | 0.014% | 0.012% | 8.4 |
| All · fixed | 699,768 | 85,328 | 785,096 | 785,074 | 22 | 2.165% | 1.973% | 8,108.6 |
| All · learning | 615,078 | 62,187 | 677,265 | 677,249 | 16 | 3.910% | 3.465% | 13,368.0 |

The last three columns use uniform orders. Stop includes hitting the miss limit on the last slot. Early counts stops before slot eight. Untried gives the expected total number of slots left untouched across the matched positions.

## Scope and reproduction

The 10,000 full-reading trials reuse the ten practice dates in the [original comparison](breakdown.md). The scored positions cover 15,742 distinct dated boards. Repeated choices count at their original frequency. These calculations supply no new training labels or news dates. They describe the fixed reader on these puzzles and cannot predict human behaviour.

The [full tables](order_study.json) include exact frequencies by date and reader. The [compressed records](order_outcomes.jsonl.gz) preserve individual board distributions. Run `python -B -m tools.order_study --check` to recount the saved distributions. Run `python -B -m tools.order_study --check --replay` to repeat the complete calculation.

Study digest `6f13047d5e3056361b8def47f134156f212f2f1121840713d1245f105cca6943`
