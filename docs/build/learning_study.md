# Can the editor recognize a partial hint?

## Question and decision rule

One lead in a title is different from a fully described event or a fact buried in paragraph five. The original four rates grouped all three into two levels of headline support. Test a fifth rate for partial hints. Keep the two full-text rates separate. Compare policies before opening any training, audit or final dates.

An exploratory sweep at 07:09 IST on 1 January used 16 and 18–20 December, before the last small wording changes. It selected one layout at a time from grid seeds 0–7 and sample seeds 0–35, kept the first occurrence of a decision per date and used the initial estimates. 770 distinct puzzles gave 18,404 attempts. We inspected multiple ways of grouping the attempts. The following cutoffs are exploratory choices.

| Headline support | Editorial rule | Headline-only observations | Correct | Full-report observations | Correct |
| --- | --- | ---: | ---: | ---: | ---: |
| Strong | A title excerpt, or at least two shared anchors and at least half of the clue's terms shared | 6,700 | 95.8% | 3,349 | 98.6% |
| Partial | Remaining cases with at least one fifth of terms shared | 3,002 | 52.5% | 1,514 | 96.2% |
| Low | Less than one fifth shared | 2,547 | 2.0% | 1,292 | 94.6% |

An anchor is a distinct informative term present in the source title and the clue. The fixed stop list removes function words and common filler. The table describes this sample only. The same clue occurs in several grids. It does not initialize any learned rates.

## Plan recorded before running the comparison

- Keep the original editorial choices, player, base counts and stop rules. Give the extra partial-hint group a symmetric prior of three hits and three misses. The original wording type still determines the specialist's group. With the extra group switched off, use the original two headline groups. Change no clue text, reading budget, layout or validation policy between arms.
- Compare 250 five-round trials of each method on 16–20 December. Use full news, sample size 16, seed 0 and one new grid search per ten trials. Run a further 25 trials per method, each with a fresh search and all available layouts, to check the case closest to the assignment. Pair the search seeds and layouts between methods. Each method also has its own control using the initial rates.
- Measure the learned policy on rounds 2–5. Prefer the extra rate if it lowers mean distance and mean squared prediction error on the sampled trials, without reducing all-three successes by more than two percentage points or raising early exits by more than one point. Require no increase in mean distance on the full searches. Tie or inconclusive evidence favors the simpler method.
- Once the decision is made, repeat the comparison on 11–15 December for confirmation and publish both outcomes. These dates have already been used for integration, coverage and baseline diagnostics. Both blocks are development data. Neither can establish performance on unseen news. The final training run always starts with the declared priors.

## Decision · 07:30 IST, 1 January 2027

**Use five rates.** The [16–20 December study](learning_design.json) met all five criteria before running the confirmation block. The two conditions have matching geometry and selection fingerprints. On sampled trials, mean distance fell from 0.4657 to 0.2587 and prediction error from 0.0945 to 0.0592. All three readers landed in range together on 46.0% of boards, up from 25.9%. Early exits fell from 1.6% to 1.4%. With a fresh pool and no layout sampling, mean distance fell from 0.4367 to 0.1600. Retain this grouping regardless of the next practice block. No counts carry over from either study.

## Confirmation and limitations

The [11–15 December block](learning_confirmation.json) did **not** confirm the overall improvement. On 1,000 sampled boards the new group produced 23 extra joint successes and 11 fewer early stops. But individual scores in range fell by 20 out of 3,000, average distance rose by 0.014 and prediction error increased. Full searches showed a similar split. The second block by itself would favor four rates under the original rule. We retained the five rates selected at [the design checkpoint](https://github.com/Junaid2-7777/john-crossword/commit/be1e6d8).

| Dates, December | Layouts per selection | Rates | Plays in range | All three | Early stops | Mean distance | Prediction error | Control distance |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 16–20 | Up to 16 | 4 | 1,823 / 3,000 | 259 / 1,000 | 49 | 0.4657 | 0.0945 | 1.0747 |
| 16–20 | Up to 16 | 5 | 2,277 / 3,000 | 460 / 1,000 | 41 | 0.2587 | 0.0592 | 1.0770 |
| 16–20 | All | 4 | 183 / 300 | 23 / 100 | 7 | 0.4367 | 0.0990 | 1.1333 |
| 16–20 | All | 5 | 255 / 300 | 65 / 100 | 2 | 0.1600 | 0.0467 | 1.1267 |
| 11–15 | Up to 16 | 4 | 1,927 / 3,000 | 133 / 1,000 | 153 | 0.4110 | 0.0911 | 0.4797 |
| 11–15 | Up to 16 | 5 | 1,907 / 3,000 | 156 / 1,000 | 142 | 0.4250 | 0.0926 | 0.5117 |
| 11–15 | All | 4 | 193 / 300 | 14 / 100 | 17 | 0.4133 | 0.0915 | 0.4900 |
| 11–15 | All | 5 | 188 / 300 | 16 / 100 | 14 | 0.4333 | 0.0917 | 0.5267 |

The table covers rounds 2–5. The four-rate and five-rate arms each use the boards their own creator selected. Differences in their forecast errors combine prediction accuracy and a change in which questions the readers faced. The later large studies also compare initial and updated probabilities on exactly the same attempted entries. Prediction error is the mean squared difference between the pre-play hit probability and the outcome on reached slots. An early stop leaves an entry untried. Each control chooses with its own fixed initial rates. Adding the group can change that choice even before learning. All rows used the full reading edition. “All” means evaluating every retained layout up to the 256-layout cap.

Across both blocks, including round one and the control when its board differed, the measurements required 26,967 actual reader plays and 215,194 attempts. Puzzles can repeat, and the same articles, dates and fixed readers recur throughout. The two arms include the same available clues. The prepared banks differ only in which clues have a partial headline tag.

## Reproduce

Use a checkout of [727d526](https://github.com/Junaid2-7777/john-crossword/commit/727d526) for these original studies. They preceded both the wording and topic changes. Run these commands separately in order. The scripts recompile the practice clues, check identical layouts, draws and search counts, then compare with the saved evidence. They never open the formal dates.

```sh
python -B -m tools.learning_study design --check
python -B -m tools.learning_study confirmation --check
```
