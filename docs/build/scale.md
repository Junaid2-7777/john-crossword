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

## Replications · 11:30 IST, 1 January 2027

Two more runs will each use **exactly the original 30,000 trials**. The ten dates, three budgets, training resets, search settings, seeds, prediction rule, fixed comparison and reader code stay the same. Lock decisions before seeing the new outcomes. Do not pick a version by score. Keep the five registered training dates and five evaluation dates closed.

1. **Wording.** Reuse the original ten article editions and English analyses. Apply the [blind review](wording_review.md) revision to the writer. The engine manifest is `ec2017ad0452d830f4ac5da7519a74c58b6d3465f819898f1a3aa3e99304172c`. Use its own checkout and journal. Run `python -B -m tools.release benchmark --publish` inside that checkout, then `python -B -m tools.scale_report revised --write` and repeat with `--check`. Only retain the compact comparisons in this repository. The large private indexes for this run are for the repeatability check. To regenerate them, repeat the schedule on the same revision.
2. **Final procedure.** A separate code review of these development articles found a political league and a historical century counted as sports, a non-financial use of *trade* treated as business and a match score shortened at a comma. Address subject access and factual fidelity before formal collection. The combined changes may affect the selected stories, clues, candidate pools and subsequent choices. Rebuild the ten practice inputs from their original cached pages. Record the differences before the run. Only this final procedure goes forward to the bundled practice indexes, registration and unseen dates.

Use full reading for formal training and evaluation. It was feasible in the first run. The 100-article cap finished slightly closer on the first ten-date comparison. Broad access follows the reading rule and avoids withholding eligible reports to optimise a development score. All three schedules together still cover **ten distinct practice dates**.

## Final procedure before its schedule · 11:46 IST

The [access review](subject_review.md), [complete sports scores](score_phrases.md) and [sparse construction check](edition.md#when-good-grids-leave-no-usable-clues) precede the final replication. The two earlier schedules retain their previous engines. We changed the pruning of the spare search after the ten-per-topic plan could not build 17 December under the amended topics. The same articles, seed, 50,000-node cap and editorial limits now yield 24 eligible answer sets for that date. No scores entered this correction. The budget, trial schedule and unchanged reader make comparisons possible. They cannot isolate the effect of the access changes from the search correction.

The engine manifest digest for the bundled run is `f356b6163c73f22fce7983e0849e39114ec86253b3fb3496228d2e4453ca3f4a`. Use `python -B -m tools.release benchmark --publish` for a fresh maintainer run. This checkout uses `.work/registration` for its private journal. Verify the existing indexes with `python -B -m tools.scale_report registered --check`. JSON content comparisons omit timing and package metadata that change across machines.

The [wording comparison](scale_results.md) is a historical export. Its “released checkout” refers to [b32e5ec](https://github.com/Junaid2-7777/john-crossword/commit/b32e5ec). Use that revision for the wording commands above, regenerating its three indexes and local comparison before `revised --check`. The first schedule used [ac8f1d7](https://github.com/Junaid2-7777/john-crossword/commit/ac8f1d7). The matching original summary and checker are available together at [2fc2c53](https://github.com/Junaid2-7777/john-crossword/commit/2fc2c53).

## What if the creator keeps learning? · 12:07 IST

The assignment requires exactly five updates. A separate practice study will follow **ten consecutive news days** per trial and use every retained layout, as in formal training. This addresses two limits of the large practice indexes. They reset after five dates and each selection considers up to 16 retained layouts.

Use C and the ten full practice editions in chronological order, 11–20 December 2026. Run 256 trials with grid-search offsets 0–255. Each offset applies to all ten dates of a trial. Include search fallbacks. Keep selection seed 0. Start each trial at the original priors. Play once on each of days 1–5, updating after each puzzle. Compare four policies from day six onwards.

| Policy | Counts on day six | Further updates |
| --- | --- | --- |
| A · Continue | End of day five | Own plays |
| B · Freeze | End of day five | None |
| C · Restart | Initial priors | Own plays |
| D · Fixed | Initial priors | None |

Before any play on each date, seal all choices on that day’s common search. Share deterministic plays for identical choices within that date and trial. The first A/B and C/D choices must coincide. For **days seven to ten**, compare A with B to measure continued learning and A with C to measure the effect of carrying earlier observations. For **days six to ten**, compare B with D to measure whether the five updates transfer without further feedback.

Use mean words outside the target per reader as the primary measurement. Track both sides of the target, joint scores, skips, distinct choices and actual executions. Publish all results regardless of direction. These are ten reused practice dates. Correlated searches cannot estimate variation across a fresh month of news. No rate, puzzle, outcome or configuration choice from this study enters formal training.
