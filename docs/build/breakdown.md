# Where the practice scores changed

On the [C run](scale_registered.md) with full reading, the creators chose different puzzles on **34,598 of 40,000** paired decisions after round one. Learning gained **13,454** joint successes and lost **964**. Both succeeded on 2,240 pairs. A joint success puts all three readers at five or six solves on the same board.

This descriptive analysis reuses ten December 2026 practice dates. Each of 10,000 five-day trials started fresh on 11 or 16 December. The first choices matched by design. Each remaining date contributes 5,000 pairs, including unchanged choices. Practice sampled up to 16 layouts at a time. Formal selection considers every retained layout. Repeated news and readers limit what this can say about new dates or human solvers.

## Which side of the target moved?

Mean distance changed by **-0.4941** words per reader. Across 120,000 reader comparisons the shortfall below five changed by +8,960 words and the excess above six by -68,252 words. Their sum divided by reader comparisons gives the mean change.

Fixed and Learning show mean words outside the target. Δ means learning minus fixed. Negative distance changes favour learning. The last two columns count changes in the number of reader scores on either side of the target.

| Reader | Fixed | Learning | Δ distance | Δ below 5 | Δ above 6 |
| --- | --- | ---: | ---: | ---: | ---: |
| Sports | 0.6490 | 0.1852 | -0.4638 | +840 | -15,631 |
| Entertainment | 0.5910 | 0.3111 | -0.2799 | +5,287 | -14,228 |
| Current affairs | 1.1406 | 0.4019 | -0.7387 | +1,287 | -17,560 |

## How much did any one date matter?

Gains count boards where only the learning choice achieved joint success. Losses count the reverse. The final column recomputes the overall distance change after excluding that date’s scores. The original learning history stays intact.

| Dec | Fixed | Learning | Δ distance | Δ below 5 | Δ above 6 | Gains | Losses | Δ without date |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 12 | 0.4239 | 0.4255 | +0.0015 | +2,274 | -3,096 | 514 | 315 | -0.5649 |
| 13 | 0.4759 | 0.4026 | -0.0733 | +64 | -628 | 422 | 62 | -0.5542 |
| 14 | 0.6197 | 0.3917 | -0.2280 | +944 | -3,254 | 686 | 41 | -0.5321 |
| 15 | 0.5235 | 0.2739 | -0.2495 | +532 | -3,488 | 1,486 | 398 | -0.5290 |
| 17 | 1.0527 | 0.3589 | -0.6937 | +732 | -7,074 | 716 | 2 | -0.4656 |
| 18 | 1.1481 | 0.1857 | -0.9625 | +946 | -10,470 | 3,116 | 11 | -0.4272 |
| 19 | 1.1375 | 0.2063 | -0.9312 | +453 | -9,510 | 3,006 | 62 | -0.4317 |
| 20 | 0.9668 | 0.1507 | -0.8161 | +1,469 | -9,899 | 3,508 | 73 | -0.4481 |

Omitting each scored date in turn gives **-0.5649 to -0.4272** words per reader. This range describes sensitivity to score weighting. It provides no confidence interval. Each date always occupied the same round, so date and learning stage are inseparable.

## Which forecasts changed the error?

The paired Brier change was **-0.053410** across 955,942 attempted slots in rounds 2–5. Both sets of probabilities score the same attempts on the learning boards. Blanks count as misses. Skipped slots supply no label. Negative contributions reduce prediction error.

| Reading and hint | Attempts, rounds 1–5 | Hits, rounds 1–5 | Contribution |
| --- | --- | ---: | ---: |
| Full text, direct | 226,508 | 224,145 | -0.003596 |
| Full text, indirect | 172,896 | 161,728 | -0.008100 |
| Headline, strong | 414,751 | 409,109 | -0.029510 |
| Headline, partial | 162,317 | 90,006 | +0.002160 |
| Headline, low | 219,460 | 5,837 | -0.014364 |

The [calibration summaries](suite.md#reading-the-numbers) cover all five rounds. Within each group, subtract the initial mean squared error from the updated error. Multiply by that group’s attempts, then divide by the total attempted slots in rounds 2–5. Round one contributes zero to every numerator because both forecasts started alike. The unrounded contributions sum to the paired change. They describe forecast error on reached clues. They cannot attribute a better puzzle choice to any one rate.

## Reproduce offline

Run `python -B -m tools.learning_breakdown --check` at the repository root. The [tool](../../tools/learning_breakdown.py) checks the public full-reading index against [C’s recorded identity and summary](scale_registered.json), reads both scores from each header and uses the exported calibration groups. It runs no players. The [breakdown](breakdown.json) includes the source digests and unrounded results.
