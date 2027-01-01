# A paired test of the size of the reading pool

## Plan · 07:39 IST, 1 January 2027

Compare **10,000 five-day trials at each of three reading budgets**. This expands the initial [500-trial proposal](../research/scale.md). Use the engine at [ac8f1d7](https://github.com/Junaid2-7777/john-crossword/commit/ac8f1d7) and the ten registered development dates only. The engine manifest digest is `5092a96c7cf1843067fd949ba3e6cc93e82af90061f61df2f0b220767016b6f4`.

- Compare the full edition with up to ten and up to 100 reports **per topic**. Capped sets use the same pre-play prioritisation. At every budget players see all selected headlines and only their own subject in full. The creator can choose entries only from the selected stories. A separate [fixed-puzzle study](reading_study.md) isolates the effect of reading more material.
- Alternate 11–15 and 16–20 December. Reset all five rate pairs for every new trial. Use seed 0, selection samples of 16 layouts or the whole pool when smaller, and a fresh construction seed every 25 visits to the block. Use the same schedule across all budgets. One standard search allows up to 256 layouts and 50,000 nodes. Budgets can yield different layouts. The learning and fixed creators within a budget face identical options each day.
- Each side plays the selected puzzle before seeing any result for that day. If both choose identically, reuse the independent reader traces for the control and count those executions only once. Count unique puzzles and answer sets separately. The first round must agree and is excluded from the primary comparison. The [suite](suite.md) then measures average distance outside five or six correct answers per reader, joint success, misses, skipped clues, prediction error and differences from the initial policy. Report both blocks.
- Prefer full coverage for the official run if the inputs pass source and topic checks and a CPU run is practical. The full edition makes every public headline available, supports later review and avoids using editorial preferences to decide which distractors readers see. Include outcomes even if a cap scores better. No estimate, trial result or prior puzzle becomes training data.
- Use one CPU worker, the same stateless reader code and local article indexes. Training and final play add fresh process isolation per reader. The unit of news diversity is the date. Even 150,000 paired decisions here use just ten dates. Neither reader repetitions nor grid choices are independent days.

## Reproduce the schedule locally

From the root run `python -B -m tools.release benchmark`. The private journal under `.work/release` supports recovery by rerunning the same command. For one budget add `--budget 10`, `--budget 100` or `--budget full`. Each run has a fixed name and requires an exact match of the code, configuration and dates to resume. The regular dashboard can run other sizes under Runs.

The maintainer's `--publish` option writes verified reference files inside this checkout. It never uploads a result. It checks every journal record against the portable index, recomputes all totals and reconstructs selected full replays.
