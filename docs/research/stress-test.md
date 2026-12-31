# Can five rounds actually help?

**Sometimes.** We tested the proposed selection rule against invented players before building the engine. If clue variants genuinely differ and initial estimates are wrong, feedback can help. It can also make a good prior worse. The experiment checks the logic of the design and gives us failure cases to look for. It measures no news crossword, real solver or human.

## Experiment

Use the [four probability cells and stopping calculation](learning.md). Fix three sports, three entertainment and two current affairs entries, each with two equally fair clue choices. Everyone can form all eight answers. The number of direct clues in each topic defines 4 × 4 × 3 = 48 choices. Score them with the proposed mean plus half worst-persona expected distance. Break ties in ascending order of the three counts. The initial policy selects (3, 3, 1).

The table reports **mean words outside [5, 6] per persona**, averaged across 2,048 simulated histories in each row. Lower is better. This reporting metric omits the worst-persona penalty used in selection. The last column counts changes of choice from the frozen policy after five updates. “Known rates” uses the exact invented rates to select a choice under the same objective. It is a diagnostic reference unavailable to the real creator.

| Invented hit probabilities in order FD, FI, HD, HI | Frozen | Entering round 5 | After round 5 | Known rates | Changed / 2,048 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Prior correct (5/6, 4/6, 4/6, 2/6) | 0.5780 | 0.5982 | 0.5965 | 0.5780 | 1,017 |
| Easier (0.95, 0.85, 0.85, 0.60) | 0.9849 | 0.6308 | 0.6181 | 0.5710 | 2,048 |
| Harder (0.70, 0.50, 0.45, 0.20) | 1.2944 | 1.1986 | 1.1926 | 1.1830 | 2,048 |
| All 0.70 | 0.6691 | 0.6691 | 0.6691 | 0.6691 | 1,764 |
| All 0.25 | 3.4434 | 3.4434 | 3.4434 | 3.4434 | 2,030 |
| All 0.95 | 1.6072 | 1.6072 | 1.6072 | 1.6072 | 2,047 |

F and H mean full and headline access to the cited story. D and I mean direct and indirect. The “after” column analytically evaluates the choice made with the fifth update. It does not simulate a sixth learning round.

## What to do with these results

- If every version is a near-copy of a headline, a solver may ace everything. If every clue depends on a hidden sentence, a reader may abandon the grid. The last two rows show that no amount of switching variants helps either flat case. Test actual variation on practice days before committing to the run.
- When the initial rates are accurate, estimation noise alone made the result worse in 1,017 histories. A graph of rising solve counts would also reward crossing the target into “too easy.” Keep the fixed baseline, distance to the band, per-persona scores and complete failed cases.
- The known-rate choices are (3, 3, 1), (0, 1, 1), (3, 3, 2) and (0, 0, 0) for each flat row. In the hard regime even the best available direct mix leaves considerable error. Invest in clue quality and useful variety. Do not restrict the player's vocabulary to manufacture easier-to-control outcomes.
- Assumptions are deliberately favorable. The toy player ranks clues perfectly by its own true probabilities, then outcomes are independent, stationary and stochastic. The planned reader is deterministic and has crossing interactions. Its measured improvement could be zero or negative. The 12,288 histories do not increase the sample size for the actual assignment.

## Reproduction recipe

1. For each row set unsigned integer `x = 1`. For each history reset only the four prior count pairs from [learning.md](learning.md). Keep the random stream continuous within the row.
2. At each step enumerate the triples with sports outermost, entertainment next and current affairs innermost. Within each topic direct slots come first. Estimate the loss using the **current** rates and descending estimated solve order. Keep the first candidate unless another beats its score by more than 1e−12.
3. Evaluate the selected triple by sorting each persona's eight slots by decreasing **true** hit probability with stable slot ties. For each persona in sports, entertainment, current affairs order, generate eight draws in that order. Each time set `x = (1664525 × x + 1013904223) mod 2^32`. A draw hits when `x / 2^32` is below that slot's true probability. Consume but ignore all draws after termination. A hit resets the miss streak. Add the observed successes and misses across all three plays to their respective cells only after the shared puzzle is finished.
4. Repeat for five updates. Record the choice immediately before and immediately after the last update. For each of these choices compute the expected distance under the true rates and true ordering via the stopping recurrence. Average over personas and then histories. Evaluate the frozen and known-rate choices the same way. The frozen and known-rate results are analytic constants for each row.
5. The original calculation and an independent reimplementation of this recipe agreed on all displayed distances and choice counts on 1 January 2027. The pseudo-random generator only serves to reproduce this toy comparison. The proposed real player uses no outcome sampling.
