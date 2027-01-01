# Could the creator predict who would solve five or six words?

All three readers reached the target together on **1 of 3 puzzles**. Across the three final dates **5 of 9 scores** were in range. Their mean distance outside five or six was 0.444 words.

With the trained estimates, mean squared error on the nine target predictions was **lower**. Both forecasts refer to the same chosen puzzles. This comparison tests the predictions. There was no second set of final boards to test the effect on puzzle choice.

| News | Plays | Scores in range | All three | Initial error | Updated error | Change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026-12-28 | 3 | 1 | 0 | 0.243654 | 0.188202 | -0.055453 |
| 2026-12-29 | 3 | 1 | 0 | 0.223774 | 0.387639 | +0.163864 |
| 2027-01-01 | 3 | 3 | 1 | 0.252449 | 0.055006 | -0.197443 |
| All finals | 9 | 5 | 1 | 0.239959 | 0.210282 | -0.029677 |

## Each prediction and its outcome

The creator gave each reader a probability of solving five or six. A score of five or six counts as one, any other score as zero. For each prediction, square the difference between its probability and that outcome. The tables above average those errors before rounding. A negative change favors learning.

| News date | Reader | Solved | Tried | Initial chance | Trained chance | In range |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 2026-12-28 | Sports | 5 | 8 | 46.87% | 75.83% | Yes |
| 2026-12-28 | Entertainment | 4 | 8 | 36.59% | 45.78% | No |
| 2026-12-28 | Current affairs | 7 | 8 | 56.10% | 54.46% | No |
| 2026-12-29 | Sports | 7 | 8 | 53.74% | 77.55% | No |
| 2026-12-29 | Entertainment | 4 | 8 | 40.78% | 59.49% | No |
| 2026-12-29 | Current affairs | 6 | 8 | 53.50% | 54.43% | Yes |
| 2027-01-01 | Sports | 6 | 8 | 50.39% | 76.59% | Yes |
| 2027-01-01 | Entertainment | 6 | 8 | 44.44% | 75.44% | Yes |
| 2027-01-01 | Current affairs | 6 | 8 | 54.99% | 77.66% | Yes |

## The earlier dates

These results were already available when the [plan](target_plan.md) was recorded. Training uses only previous updates. The follow-up uses all five. The table excludes the shared first day and every control play.

| News | Plays | Scores in range | All three | Initial error | Updated error | Change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Training rounds 2–5 | 12 | 7 | 0 | 0.244863 | 0.248838 | +0.003975 |
| Two follow-up dates | 6 | 4 | 0 | 0.274005 | 0.097814 | -0.176190 |

A better forecast of an individual guess can coexist with a worse prediction of the final score. The creator assumes independent hits and tries the highest estimated chances first. The reader can use confirmed letters and choose a different order. Readers share each puzzle, and three dates provide little evidence about a new month or human players.

In **Results → Evaluation** inspect any date and reader. The [data](target_forecast.json) include every probability pair. Run `python -B -m tools.target_forecast --check` to verify the saved reports and recount all 256 possible hit and miss patterns per forecast. It uses the [registered stopping rules](player.md) and starts no additional plays.
