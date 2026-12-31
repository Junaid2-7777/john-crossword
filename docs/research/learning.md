# How the creator can learn in five rounds

Planning notes for the [assignment](../../init/dubdub%20AI%20intern%20assignment%20-%20crossword%20engine.pdf). This is a proposed experiment. No engine scores or human playtest results have been collected.

**Recommendation.** Let the creator learn which kinds of clues the player can solve. Use those estimates to choose one shared puzzle each day. Save enough information to answer a concrete question after any round. With today's news and the original estimates, would we have chosen a different puzzle, and would it have played better?

## Why a small model

Five days provide **five selections, 15 plays, 40 slots and at most 120 attempted answers** under a one-attempt policy. All three players see the same clues. Solving one word changes the evidence for neighboring words. A count of 120 would overstate how many independent examples we have. Only four updates can affect another training puzzle. The fifth must still run because it prepares the final creator.

| Evidence | Implication for this assignment |
| --- | --- |
| [Yannakakis and Togelius, experience-driven procedural content generation](https://yannakakis.net/wp-content/uploads/2015/11/PID3821875.pdf), section on content quality, distinguishes direct estimates, simulations and interactive evaluation. [Togelius et al., search-based generation](https://course.ccs.neu.edu/cs5150f13/readings/togelius_sbpcg.pdf) separates the representation of a candidate from its evaluation. | Produce a pool of valid grids and grounded clue variants, rank with a cheap estimate, then observe actual play once on the committed choice. Keep editorial checks outside the score. |
| [González-Duque, Palm and Risi, 2021](https://arxiv.org/pdf/2105.08484), sections IV–V and Table I, targeted Sudoku completion time via a prior and sequential adjustment. Their input was a single hint count. Table I shows the Bayesian approach had *higher* absolute error than binary search at iterations 4 and 5 despite lower pooled error. | A short run can move in either direction. Use their idea of measuring distance to a goal and comparing to a simple baseline. Their results give no guarantee for three personas, changing news and interacting clues. |
| [Thanasuan and Mueller, 2014](https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2014.01018/full) compared models with expert and novice crossword play. Meaning and known letters both mattered, and solvers differed in how they used them. | Allow the player to exploit confirmed intersections. Record known letters at each attempt for diagnosis. Avoid fitting a separate parameter for every crossing pattern from five puzzles. |
| [Holmgård et al., procedural personas](https://arxiv.org/abs/1802.06881) use different policies to test content. [Kristensen and Burelli, 2024](https://arxiv.org/abs/2401.17436) found combined simulation and cohort data valuable in a commercial puzzle game. | Evaluating fixed agents can expose failures by persona. With no human data we can only report agent outcomes. An editor can evaluate fairness separately, after the run. |
| [US10807004B2, claims 9–11 and 13](https://patents.google.com/patent/US10807004B2/en#claims) describes relating success rates to game configuration seeds and later selecting or reclassifying seeds. | A historical example of adjusting content from progress data. In this assignment a new day's news makes a seed's past success a poor transferable feature. Keep seeds fixed for reproducibility and learn portable clue properties instead. This is a technical comparison only. |

A separate item-response parameter for every word would have at most three observations per daily slot, and usually no reuse the next day. The [Rasch formulation](https://mc-stan.org/docs/stan-users-guide/regression.html#item-response-theory-models) also requires attention to identifiability. A bandit over whole puzzles gets one observation per action before the day's actions disappear. Rewriting a long prompt from three scores makes changes hard to attribute. Retain the two actionable choices the creator controls directly, **which stories to include and how directly to clue their answers**.

## What can enter the state

1. Before any play, freeze the day's permitted reading views and all eligible variants. Derive two labels for each persona and variant. **Full** means that persona can read the cited story's body. **Headline** means it only sees that story's title, even if other stories discuss the same event. **Direct** keeps an explicit identifying hook from the story, such as a co-star, opponent or distinctive figure. **Indirect** uses another supported fact or a natural paraphrase. Both must identify a fair answer. Store the cue type and evidence for it when the variant is made. Do not relabel a clue after a miss.
2. Compute an independent accessibility check. Can the exact normalized answer be formed by the frozen candidate span rules anywhere in the allowed reading view, including other headlines? Count true candidate boundaries, lengths and filters. A matching substring inside another word is insufficient. This is a creator-side static check. Never ask the player for rankings or guesses, and never send the player these labels, coverage flags, selected source mappings or solution.
3. Prefer **eight answers accessible to everyone**. First exhaust a fixed expansion schedule for that tier. Only if unavailable, permit seven shared answers and at most one specialist answer supported by at least two crossings. Require the eighth to be accessible to someone. Log the exception, search budget and coverage per persona. Fail visibly below this floor. Choose the coverage tier **before** scoring, identically for both policies. Never discard an accessible candidate to manufacture a miss. These thresholds are proposed editorial guardrails, additional to the assignment.
4. If an answer is absent from the allowed candidate universe, a retrieval-only player cannot produce it. Set its forecast to zero, record that limitation separately and omit it from learned rates. If the player also permits a completely crossed word, require at least one unchecked letter on any such missing answer so that the zero remains valid. Two helpful letters do not supply an entire three-letter answer. Report the accessible count as an upper bound under these assumptions, never as a solve prediction. An unexpected success on a structural zero invalidates the audit.
5. For the selected puzzle the referee records one committed attempt per visited slot, with an exact match, a wrong guess or an empty guess. Both kinds of miss advance the streak. A success resets it. Only accepted guesses reveal their own letters. Stop immediately at the persona's limit, even on the last slot. Reconstruct accepted letters, attempts, give-up status and totals independently from the final trace. A malformed trace or infrastructure failure invalidates the round.

Only the selected puzzle's **observed play** updates the counts. The day's material and predeclared features describe what was offered. Neither the estimated scores, a model's critique, a human review nor baseline results are training labels. The player gets fresh state for every persona and puzzle. Persist no article text, guesses or answer vocabulary in the creator's learned state.

## Four learned rates

Pool across personas by view and clue type. These suggested starting values encode a weak ordering of expected difficulty, with six prior observations per cell. They are assumptions to freeze before the run. They cannot force any particular player outcome.

| View of cited source | Cue | Initial successes | Initial misses | Initial estimate |
| --- | --- | ---: | ---: | ---: |
| Full | Direct | 5 | 1 | 0.833 |
| Full | Indirect | 4 | 2 | 0.667 |
| Headline | Direct | 4 | 2 | 0.667 |
| Headline | Indirect | 2 | 4 | 0.333 |

For each cell with current counts `(a,b)`, let `s` be correct accessible attempts and `m` wrong or blank accessible attempts in **all three** plays. After all three end, update `(a,b) ← (a+s,b+m)`. The next estimate is `(a+s)/(a+b+s+m)`. Zero observed attempts leaves the cell unchanged. Keep exact counts and round only for display. The [Beta–Binomial update in Bayes Rules!, §4.3.2](https://www.bayesrulesbook.com/chapter-4) shows why the estimate shrinks small samples toward the starting rate. Here the counts are a smoothing device. Shared words, deterministic solvers and crossings break the independent-trials assumptions needed to interpret the resulting uncertainty literally.

**A skipped word is unknown.** The stopping rule selects which clues get labels. Even among attempts, the solver may prefer obvious clues first. As in the [selective labels problem](https://www.cs.cornell.edu/home/kleinber/kdd17-selective.pdf), an observed success rate describes the examples actually reached. Excluding unvisited slots avoids inventing failures, yet does not remove selection bias. Report reached counts by cell, and give each unreachable or unvisited slot zero credit in the actual puzzle total. A low total still matters even when individual labels are missing.

## Choosing tomorrow's puzzle

For each valid candidate and persona, assign each slot its estimate `p`. Approximate play order by decreasing `p`, breaking ties by grid number then across before down. This does not prescribe the real player's choices. It can underestimate early quits if the player wrongly favors distractors. Measure the discrepancy between estimated and actual order and stopping frequency.

Define `d(k) = max(0, 5 − k, k − 6)`. Solving 4 or 7 costs one word. Solving 5 or 6 costs zero. A forecast split equally between 3 and 8 averages 5.5 yet costs two words every time. Score **expected distance**, avoiding that trap.

1. Start with probability mass 1 at `(solved=0, consecutive_misses=0)`.
2. At the next slot with forecast `p`, move mass `w·p` from each active state `(k,r)` to `(k+1,0)` and mass `w·(1−p)` to `(k,r+1)`. Sum contributions to equal states. Preserve all mass that already reached the persona's stop limit (3, 4 or 6) without further updates.
3. After eight slots, sum over streaks to get `P(k)`. Record `L = Σ P(k)·d(k)`, `P(5)+P(6)`, and probability of stopping. Rank candidates by **smallest** `mean(L_sports, L_entertainment, L_current) + 0.5 × max(L_sports, L_entertainment, L_current)`. This proposed weight makes one poorly served reader consequential. Resolve equal scores by fixed editorial quality, then stable candidate ID.
4. Commit one shared puzzle and its forecasts before running any player. Each new day starts with the prior day's updated counts. Retain the chosen ID and the best alternative under the original counts from the identical, immutable candidate pool. Show if a clue variant, topic, answer or layout changed, or if there was no decision change.

This recurrence is exact for a fixed order and independent outcomes at the estimated rates. It approximates the real player. Dependence through crossings and article ambiguity remains, and pooling discards persona-specific differences within each cell. A practical speedup leaves the score unchanged. Cache each forecast by **four bin counts, structural-zero count, miss limit and state version**. There are at most 495 five-part count vectors summing to eight, even before coverage constraints. Two variants per slot yield at most 256 combinations per geometry. If resources are tight, keep the same scorer and cap the number of geometries *before* adaptive ranking, identically for both policies.

## Worked example with invented plays

Consider eight accessible answers. Slots 1–3 are sports, 4–6 entertainment, 7–8 current affairs. Slots 2, 6 and 8 have indirect clues. The rest are direct. For this illustration only, number slots consecutively and mark a hit with `+`, a wrong guess with `−` and a blank with `∅`.

| Persona | Ordered attempts by slot | Result |
| --- | --- | --- |
| Sports | 1+ 2+ 3+ 4+ 5− 7− 8∅ | 4 solved, gave up, slot 6 unvisited |
| Entertainment | 4+ 5+ 6+ 1+ 3+ 7− 2− 8∅ | 5 solved, three misses at the end |
| Current affairs | 7+ 8+ 1+ 3+ 4+ 5+ 6+ 2− | 7 solved |

| Cell | Hits / attempts | Old counts → new | Next forecast |
| --- | ---: | --- | ---: |
| Full direct | 5 / 5 | (5,1) → (10,1) | 0.909 |
| Full indirect | 3 / 3 | (4,2) → (7,2) | 0.778 |
| Headline direct | 7 / 10 | (4,2) → (11,5) | 0.688 |
| Headline indirect | 1 / 5 | (2,4) → (3,8) | 0.273 |

There are 23 attempts, 16 hits and seven misses. The three totals average 5.33, yet only **one** persona reached the goal. The mean distance is 2/3. Counting sports slot 6 as another miss would wrongly depress the last estimate to 3/12.

On a new hypothetical day suppose two otherwise equal grids use the same 3/3/2 topic mix. All eight answers appear in all views. A has seven direct clues and one indirect current-affairs clue. B also gives one entertainment entry an indirect clue. Using the recurrence above with unrounded rates gives the following comparison.

| Estimates used | A score | B score | Selection |
| --- | ---: | ---: | --- |
| Frozen initial | 0.8874 | 0.9203 | A |
| After the invented plays | 0.8146 | 0.7657 | B |

The new rates suggest the entertainment fan can handle another indirect clue. For B the expected distances by persona are 0.4911, 0.4998 and 0.5225. Its estimated sports give-up probability also rises compared with A under the same updated state (0.201 versus 0.109). Log tradeoffs like this. The reversal demonstrates that the policy can change. Only subsequent real plays can establish whether the change helped.

## How to check actual improvement

**Predeclare two distinct tests.** Both use the same frozen player, same news views, same candidate budget, same editorial gates and the same tie-breaking policy. A predictor can improve without changing a single selected grid. A better puzzle can also win by chance while its predictions deteriorate.

| Test | Procedure | Reading the result |
| --- | --- | --- |
| Did selection improve? | Keep the original creator counts as a control. After sealing the adaptive run, independently select from each saved training pool using those counts and play with fresh personas. For identical choices, reuse identical deterministic outcomes or assert exact replay. Isolate all control traces from training. | Primary comparison is the signed difference **adaptive minus control** in daily mean `d(k)`, averaged over rounds 2–5. Negative favors learning. Report all five pairs, each persona's raw score, in-band count, days with all three in band, worst distance, abandoned games and days where the decision changed. Round 1 must match. |
| Did forecasts improve? | Before play, save predictions from both states for the *same selected* entries. On accessible attempted slots compare mean squared probability error `mean((p−hit)²)` for each state, where hit is 0 or 1. Log denominators, blanks, inaccessible and skipped counts. | This [test-before-update protocol](https://proceedings.mlr.press/v109/ramalho19a/ramalho19a.pdf) avoids scoring forecasts after fitting to their labels. Lower [Brier loss](https://scikit-learn.org/stable/modules/calibration.html) signals better probability predictions on that subset. It measures more than calibration and says little about unseen variants. |

Freeze the fifth updated state and **all** rules before touching the three final days. One committed puzzle per day. Run each with a fresh player. Publish all nine persona scores, all three daily distances, the number of fully in-band days, coverage and any failures. No control puzzle needs to be generated or played on final days. Use them as an honest transfer check. Comparing first and last days alone mixes news difficulty with the effect of updating. Four informative paired training days cannot support a broad claim of statistical significance. If outcomes tie, regress or depend on one day, say so. Human review of factuality, clue precision, variety and enjoyment belongs in a separate assessment after generation.

## Audit requirements for the future implementation

- **Round record.** Keep date, pool identity, player and config versions, prior state, selected and frozen-choice IDs, predicted losses, raw attempts or trace references, totals, reach, blanks, stop reasons, counts added, new state and a short deterministic explanation. On the next day link the measured change to the actual choice. If there is no change, say so. Keep evaluation-only traces separate from the five code-written updates.
- **Replay.** The initial state plus accepted traces and predeclared features must reproduce every state exactly. Refuse duplicate round IDs, invalid stop traces or a partially persisted round. Permuting the order in which personas finish must have no effect on the count update. Mutating a control trace must leave every learned count untouched.
- **Checks.** Sum all terminal probabilities to one. Test all-hit and all-miss sequences, a hit after two misses for sports, giving up on attempt eight, and no visits after a stop. Check the synthetic counts and selection flip above by enumerating at most 256 binary paths independently. Check a zero-observation cell, a title match in a different story and a substring-only false match. Verify no future-day input is read before the corresponding snapshot is allowed.
- **Failure reporting.** Report if the pool lacks diversity, forecasts collapse to one value, the baseline always ties, or actual scores remain near zero or eight. A fixed player that cannot distinguish clues is a development problem to resolve on separate practice material before freezing the experiment. Preserve failed runs and do not select a lucky seed.

## Research log

- 1 Jan 2027, 03:00 IST. Reviewed the five-round constraint, the [checker](../../init/check_puzzle.py) and the [sample](../../init/sample_puzzle.json). Identified two different targets. A puzzle earns a score from **all eight slots**, while a prediction about a particular guess can only be checked when that guess occurs.
- 03:01 IST. Traced work on adaptive content, short-horizon Bayesian difficulty selection, puzzle play simulation, human crossword play, selective labels and predictive scoring. Proposed pooled play counts and a same-day comparison against the unchanged creator. This file records the evidence, decisions and checks for the design.
- 03:02 IST. Checked the retrieval player's vocabulary restriction and separated structural absence from evidence about a clue. Reviewed the seed-classification patent and item-response alternative. Calculated a synthetic pair of decisions to check that a play update can change the selection.
- 03:04 IST. Specified the stopping recurrence, matched control and prediction audit. Reviewed the example against the three streak limits. Values in the worked comparison are from arithmetic on invented outcomes only.
- 03:04 IST. Independently recomputed the four cell counts from the toy attempt sequences. Compared binary path enumeration with the state recurrence on both candidates, both states and all three personas. The scores agreed to the displayed precision and terminal mass was one within floating-point roundoff.
