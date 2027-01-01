# What the practice studies test

The **Results → Studies** panel reads the [practice reports](scale.md) and the full-reading breakdown. Select a question, then a bar or a reading budget. The text next to each chart gives the actual counts. **Check this study** shows the command to reproduce it. The downloadable JSON includes the underlying tables.

| View | What changes | What stays the same |
| --- | --- | --- |
| Ten days | Continue updating, freeze, restart or keep the original rates | The second five dates, full reading and every retained layout at each search offset. Strategies start with the same first five days or reinitialize as specified. |
| By date | Learning versus the fixed creator by date or reader | Each of the matched draws on the ten-day full-reading practice schedule. Identical first rounds are excluded. |
| By date · Learning curve | Zero through five updates on other practice dates | The [test date](sequence_plan.md) stays fixed within each schedule. Count every order of the five training dates. |
| Five rates · Reader scores | Use earlier feedback on any subset of the five rates to choose the board | Each [saved decision](rate_plan.md) uses the same history, grid search and layout sample. Identical choices share the same three plays within that decision. |
| Five rates · Prediction error | Each forecast uses initial or updated rates | The same attempted entries from the learning creator’s puzzles. The error contributions add to the paired Brier difference before rounding. |
| More news | Extra headlines and permitted full stories | The [same 80 puzzles](reading_study.md), including the clues and solutions. |
| Clues · Clue swap | A single clue becomes more direct | The [same grid](variant_study.md), eight answers, other clues, reading and players. |
| Clues · Clue order | Each reader gets every possible order of the eight slots | The [original puzzles](order_plan.md), ranking, crossings, miss limit and answers. All 40,320 orders are equally likely in the comparison. |
| Revisions | Changes to writing, topic access and sparse search | Three schedules on the same ten dates, budgets, search offsets and reader code. Coverage and chosen puzzles can differ. |

A change in **distance** compares the mean number of words outside five or six per reader. Lower is closer. For **all three**, each puzzle contributes a success only when all three readers solve five or six. A more informative story or clue can change one reader’s score from six to seven and put them outside the target.

## Where the data come from

The complete [study index](../../tools/study_index.py) binds ten JSON reports to the practice editions, reader, engine and three current archives. From an existing release run `python -B -m tools.study_index --check`. It verifies the saved records and consistency of the tables. The individual replay commands are the stronger test of how those records were generated.

For a fresh maintainer build, complete the [three schedules](scale.md) first. Regenerate the registered comparison, the per-date breakdown and the ten-day comparison. Keep the original two schedules on their recorded revisions. Verify the reading and clue reports. Run `python -B -m tools.sequence_study --write`, `python -B -m tools.rate_study --write` and `python -B -m tools.order_study --write` in turn. Wait for all three reports and their score archives **before** creating the index with `python -B -m tools.study_index --write`. The writer protects an existing index from replacement.

`python -B -m tools.sequence_study --check` recounts every schedule and compares the weighted prefixes with explicit enumeration. Add `--replay` to repeat selection and play. The three detailed reports all identify the original full-reading archive as their source for the practice dates, engine and editions. The learning curve uses all retained layouts for each date with the original search seed. It has its own schedule. The rate and order studies use the actual paired decisions from the archive.

`python -B -m tools.rate_study --check` recounts the 32 choices per decision and compares their endpoints with the original results. Add `--replay` to rebuild every decision and replay all distinct outcomes from the articles, search pools and actual prior attempts. Only the original learner supplies the next round’s history. Each comparison concerns a single decision. Use [Try the rates](decision.md) to see one in detail.

`python -B -m tools.order_study --check` recounts the score distributions against the original five-day records. Add `--replay` to rebuild the guesses and recalculate every distribution. Each reader can start at a different clue. The chance of all three reaching the target under random ordering multiplies their three chances on each puzzle, then averages over puzzles. The number of puzzles where that outcome is possible gives a different answer. In **Replay**, open **Clue order** to inspect an actual sequence of guesses that reaches a selected score.

At runtime the panel verifies the small reports against the index and checks the included archive identifiers and public results. If those checks fail the panel stays hidden. Other verified results remain available. The practice studies use no training or final news. Repeating a date tests additional choices for that day, so the number of trials is much larger than the number of distinct dates.

## Could the choice of first clue reverse the result?

This additional check was specified at 17:16 IST on 1 January, after the order calculation started, before reading its final report. It complements the [original plan](order_plan.md). Use the same 40,000 learning and control pairs in rounds two through five. Do not select new boards or run more readers.

For each reader and each board, take the smallest and largest **distance outside five or six** with any positive count in the exact score histogram. Compute the sum across the three readers for each endpoint. A larger score can be worse, so using the highest score as the best case would give the wrong answer. Orders can vary independently by reader and board. The endpoints allow hindsight and say nothing about how likely an order is.

- If the learner's largest distance is below the control's smallest, the learner wins for every order. Reverse the comparison for a guaranteed control win.
- When two choices are identical, give identical readers the same order and count a tie. Also count a tie if every combination of orders on different boards gives the same total distance.
- Separate the remaining pairs into a possible learner win or tie, a possible control win or tie, and cases where either can strictly win. Report all six classes, including the number of identical choices within ties. Recount the original totals and the expected distances and joint rates under independent uniform orders from the saved histograms as a cross-check.

### Results across the 40,000 paired choices

The [direct recount](../../tools/order_bounds.py) agreed with the original order report on distance, actual joint successes, possible joint successes and expected joint successes under uniform orders. It counted 15,742 distinct dated boards, including every pair at its recorded frequency.

| Outcome allowed by the order of attempts | Pairs | Share |
| --- | ---: | ---: |
| Learning always closer | 5,872 | 14.68% |
| Learning closer or tied | 2,737 | 6.84% |
| Always tied | 5,637 | 14.09% |
| Either side could be closer | 23,616 | 59.04% |
| Fixed closer or tied | 1,660 | 4.15% |
| Fixed always closer | 478 | 1.20% |

Of the 5,637 ties, **5,402** came from the same chosen board. The other 235 held across all the allowed orders on two different boards. In the 23,616 reversible comparisons, a switch in the winner was possible. The count gives no probability for that switch.

On average, learning remained closer under uniform orders by 0.296 words per reader. The ordinary reader strategy gave a larger 0.494-word difference. The [original report](order_study.md) breaks down the cost. For the entertainment reader, the learner left 8,581 choices with fewer than five attainable solves, compared with 3,295 for the control. More frequent access to the target overall can coexist with harder puzzles for one reader.

Run `python -B -m tools.order_bounds` to check the six counts and the exact aggregate numerators against the saved order table. This reads only the report and compressed records, then appends a verification event to the benchmark log.
