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
