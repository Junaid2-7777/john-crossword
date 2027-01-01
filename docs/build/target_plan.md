# Did learning help predict the five-or-six target?

Recorded at 16:55 IST on 1 January 2027. The training results and two follow-up dates were already public. Collection for 28 and 29 December was under way. No final layout had been selected or played. This additional question leaves the [registered comparison](../experiment.json) and the release plan unchanged.

## One question on nine plays

On the **three final puzzles chosen by the trained creator**, compare two forecasts for each reader. One uses the initial rates and the other the five rates frozen after the last training round. Both sets of forecasts are part of each saved choice before play. Neither sees any outcome from the new day. Use **every** reader on each date, including anyone who stops early.

The event is solving exactly five or six words. Set the outcome to 1 if the reader reaches that target and 0 otherwise. For each probability use the squared difference from that outcome. Average over the nine plays, with equal weight. The **primary difference** is the frozen forecast's mean squared error minus the initial forecast's mean squared error. A negative number favors the trained forecast. Publish both errors, all nine probability pairs and outcomes, date-level results, and the direction even if it is adverse. Always show how many of the three puzzles got all readers into range together.

There are no new puzzles or reader executions in this calculation. The assigned reader decides its own order and gets crossing feedback as usual. The creator's [forecast](policy.md) assumes independent hits in descending probability order with a stop at the reader's miss limit. Check the saved distributions independently by weighting all 256 possible eight-hit-or-miss patterns, scoring only the prefix through the stopping point. A suffix beyond a stop adds no hits and its probabilities sum to one.

## What this can answer

This is a test of the probability assigned to the **target score** on each selected board. The [earlier check](training.md) measures how well the creator predicted individual guesses on attempted entries. The [follow-up](followup.md) compares two different puzzle choices for the same news. The finals have no alternative boards. Better prediction here could coexist with worse puzzle selection.

As worked examples use the same calculation on training rounds two through five and then the two follow-up boards. On each training date use only the updates from previous rounds. Keep these results separate from the nine final observations. Never include control plays or feed the diagnostic back to either agent. Three readers share each puzzle, and the three dates are too few to infer performance for another month or for human solvers.
