# Which learned rates actually change a score?

Planned at 13:13 IST on 1 January 2027 while the [registered practice schedule](scale.md) was still running. This analysis uses its full-reading archive after publication. It cannot change an engine setting, a saved trial, the date allocation or the official five updates.

## Question

A forecast can improve without changing the chosen puzzle. A different puzzle can also be worse. For every real decision after an update, what would the readers have scored if the creator had used some of the learned rates and kept the others at their starting values?

## Measurements fixed before the additional plays

- Take **all 10,000 five-day practice trials** on the final engine with full reading. Rebuild every original pair against its stored fingerprint. The first day establishes the history. There are **40,000 decisions** on rounds two through five. This reuses the same ten dates and the same original decisions.
- Keep each date, pool, 16-layout sample or smaller available set, and the history observed by the original learner. Before play, rank that sample under all **32 combinations** of the five rates. A switch uses the actual hit and miss counts from earlier rounds or their initial values. The groups are full text with a direct clue, full text with an indirect clue, and strong, low and partial headline hints, in that order.
- All switches off must reproduce the fixed choice. All on must reproduce the learning choice. Reuse the three deterministic plays whenever settings select exactly the same puzzle within a decision. Count distinct executions separately from the 1,280,000 settings evaluated. Use only the unmodified learner’s observations for the following day. Never substitute a score, a guess, a skipped clue or an invented outcome.
- The primary quantity is the average change in distance outside five or six per reader. Lower is better. For each rate consider all 120 orders in which the five switches can be turned on. Average the change when that switch is added. The resulting five [Shapley values](https://doi.org/10.1515/9781400881970-018) must sum to the observed difference between the original learning and fixed choices. Count each order equally and check the identity using integer totals before rounding.
- Publish the full table even for adverse effects. Include all three scores in range together, individual over- and undershoots, changed choices, better, tied and worse decisions, totals by day and separately by reader. Show turning on a single rate, removing one rate from the learner, and the average across orders. Keep the original choice and all score triples for inspection. Check the original endpoints against the released archive, including skipped clues.
- A single switch can change answers, wording, crossings or several of these at once. A rate's share describes the selection rule on these saved histories. It cannot establish that this kind of clue is intrinsically easier, that independently training a smaller model would give the same result or that the readers resemble people.

The [five-rate forecast comparison](scale.md) measures probability error on attempted entries. This study instead uses the words actually solved after each choice. Neither study increases the number of independent news dates.
