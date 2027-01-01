# Would choosing a different clue first have mattered?

Planned on 1 January 2027 at 15:02 IST, after seeing the [practice breakdown](breakdown.md) and before running this analysis or collecting the five training editions. The breakdown showed more untried entries when the creator learned. An early miss can prevent a reader from getting to the clue that would have supplied a useful letter. How much does the result depend on the order in which the reader attempts clues?

## What can change

Use the eight slots of each already played crossword, the same [reader](player.md), the reader’s original permitted text, fixed rankings, first-choice guess or blank, crossing feedback and consecutive miss limit. Recompute the proposed guess at each slot as the available confirmed letters change. Never give the reader an answer. An outside evaluator uses the solution to judge the proposed guess, exactly as for the recorded attempt.

The sole change is the order in which the slots are offered. Each of the **40,320** permutations has equal weight. If the reader stops after five attempts, each of the six orderings of the remaining three slots contributes to the count for that same outcome. Compute all counts exactly by reusing equivalent partial histories. The next move depends only on the remaining slots, confirmed answers and current miss streak. The actual slot order, guesses, score and stop must agree with the recorded play.

The distributions are conditional calculations on old puzzles. There are no additional news days, independent plays or new training labels. No choice, proposed answer or experienced outcome in this calculation can feed back into the creator or the player. Keep the earlier results and checks unchanged.

## Outcomes fixed in advance

Use all 10,000 full-reading trials of the final [practice engine](scale_registered.md). Reconstruct all five dates in each trial and match the original record fingerprints. Exclude the first day from the comparison as before. Include all 40,000 pairs for days two through five, even when both creators chose the same puzzle. Reuse a calculated distribution only for the same dated choice with identical recorded inputs and trace. Count unique boards separately.

1. **Main comparison.** Under a uniform order, calculate the expected distance in words from five or six solves per reader. Compare learning minus fixed with the original difference under the reader’s own strategy. Report both signs and the absolute values. Weight each paired position and each reader equally.
2. **Attainable scores.** For each creator and reader count cases where no order can reach the target, where every order reaches it and where it depends on the order. Count maximum scores below five and minimum scores above six separately. Keep the full histogram since a maximum alone cannot establish that five or six is attainable.
3. **Shared board.** Report the number of boards on which all three readers could reach the target with their own order. Under independently uniform orders, calculate the expected joint rate from the three exact in-range frequencies. Do not interpret this as a prediction for people.
4. **How much do crossings help?** Count correct proposals with no confirmed letters, hits available only after one or more waves of correct crossing feedback, actual hits and the gap to the maximum. Report the chance of stopping under uniform order and the number of untried slots. Report outcomes by scoring date as well as by reader.

## Independent checks

For a second route to the maximum, start without confirmed letters. Offer every remaining slot using the same ranking and fill all currently correct proposals together. Repeat until no further hit is available. A correct proposal stays correct when the reader learns more true letters. The top answer remains compatible, competitors can disappear, the required amount of shared text can relax and a fully confirmed entry can be copied. A move may become correct later. A wrong guess cannot unlock a new letter.

By induction every real hit lies in this final set. An order that plays all the hits in each wave before any misses realizes the maximum. Looking at the key to demonstrate such an order is permitted only in the retrospective calculation. It cannot describe what the reader knew. The maximum must match the largest occupied bin in the full order distribution. Compare the calculation with direct permutation enumeration on invented cases, including score eight, stopping on the last guess and a miss that would turn into a hit with an earlier crossing.

The [formal five updates and final three puzzles](release.md) keep the original reader and the original order. An inspection on a completed replay is local to that puzzle. Only the specified practice pairs enter the aggregate comparison.
