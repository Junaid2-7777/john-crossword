# How much can a single guess matter?

Every row uses the [original training decisions](../../submission/improvement.md). The starting rates must reproduce the control. The actual earlier attempts must reproduce the learning choice. No alternative receives a new play.

## Which earlier update changed the choice?

Each date has its own set of puzzles. A is that date’s control. Each arrow adds one earlier round of feedback without changing the date being tested. A new letter means a new selection, including a change in wording. A repeated letter means exactly the same selection.

| Decision | News date | Choices in order, starting at zero updates | Changes |
| --- | --- | --- | ---: |
| Round 2 | 2026-12-22 | A → B | 1 |
| Round 3 | 2026-12-23 | A → B → B | 1 |
| Round 4 | 2026-12-24 | A → B → B → C | 2 |
| Round 5 | 2026-12-25 | A → B → C → D → D | 3 |

## What if the counts lost one observation?

Leaving out one previous hit or miss changed the selected puzzle in **5 of 240** comparisons. In 1 the grid changed. Back to control counts changes that exactly restored the original fixed choice.

Each attempt enters once for every later decision. A round-one attempt enters four times. A round-five attempt has no later training puzzle. A blank counts as a miss. Skips never enter.

| Group | Tested | Choice changed | Grid changed | Back to control |
| --- | ---: | ---: | ---: | ---: |
| Round 2 · 2026-12-22 | 24 | 5 | 1 | 4 |
| Round 3 · 2026-12-23 | 48 | 0 | 0 | 0 |
| Round 4 · 2026-12-24 | 72 | 0 | 0 | 0 |
| Round 5 · 2026-12-25 | 96 | 0 | 0 | 0 |
| All decisions | 240 | 5 | 1 | 4 |

| Group | Tested | Choice changed | Grid changed | Back to control |
| --- | ---: | ---: | ---: | ---: |
| Full article · direct | 41 | 0 | 0 | 0 |
| Full article · indirect | 39 | 0 | 0 | 0 |
| Headline · strong | 74 | 1 | 1 | 0 |
| Headline · low | 36 | 0 | 0 | 0 |
| Headline · partial | 50 | 4 | 0 | 4 |

| Group | Tested | Choice changed | Grid changed | Back to control |
| --- | ---: | ---: | ---: | ---: |
| Hit | 191 | 4 | 0 | 4 |
| Miss | 49 | 1 | 1 | 0 |

The five estimates depend only on counts. Omitting any hit in a given group therefore has the same effect for this decision. We kept all other guesses fixed, even those made later. These comparisons describe a selection rule. They cannot tell us how the readers would have played a different history, or which selection was more enjoyable.

In **Learning → Trace feedback**, inspect a previous round, the exact reader step and its effect on the later choice. Use **Try the rates** to turn whole groups on and off. See the [plan](feedback_plan.md) and [recorded alternatives](feedback_audit.json). Run `python -B -m tools.feedback_audit --check` to verify every omission individually.
