# Could one guess change the next puzzle?

Recorded on 1 January 2027 at 15:56 IST before the [five training rounds](formal.md). Development used invented plays and the first practice trial at each reading budget. The exercise explains completed decisions. It cannot affect training, play, or a final puzzle.

The creator updates its estimates **once per round**. Within a group, a hit is a hit, whether it was the first answer or the eighth. An incorrect proposal and a blank both add one miss. When a reader stops, the remaining slots give no evidence.

## Two things to check

1. **Follow the checkpoints.** Pick each training decision from round two through round five. Hold that day’s articles, grid search, layout sample, ranking and tie-breaks fixed. Ask which puzzle would win at the start and after each *earlier* round. Starting rates must recover the exact control decision. Using every available earlier round must recover the exact learning decision. Report changes along the path, including returns to a previous choice.
2. **Leave out one outcome.** At the last checkpoint before the decision, remove one actual hit or miss and select again. Do this separately for every earlier attempt on a learning puzzle. Never remove a starting count. Hold all other observations fixed, including later clues, guesses and crossing letters. A group and outcome identify exactly which count decreases. Compute its selection once, then give every attempt of that type the same weight.

Count each pair of an earlier attempt and a later decision once. A guess in round one therefore enters four comparisons. A guess in round four enters one. The observations in round five update the frozen state and have **no** later training choice. Report how many removals change the selected puzzle, how many change the grid and how many recover the fixed choice from a different original selection. Show results per decision, by clue group and by hit or miss. Count a different wording as a different puzzle even when the grid remains identical. Preserve zeroes.

## Interpretation

This measures sensitivity of one selection to a small change in counts. It does not replay an alternate history in which an earlier guess really changed. The grouping means equally successful attempts in the same group make identical contributions. The selected board can remain unchanged even when its forecast changes. An alternate board has no measured score here unless it already matches an original choice.

For an example, use the first training round where learning chose differently from control, regardless of score. Describe the smallest group or groups of earlier observations that can reproduce it using [Try the rates](decision.md). If every choice matches the control, explain a changed forecast instead. Keep the measured improvement comparison separate.
