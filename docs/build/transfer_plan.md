# Does it help to remember which clues worked?

Planned at 13:52 IST on 1 January 2027, before collecting training or either extra edition. This is a separate, post-training diagnostic. The [official schedule](release.md), the frozen creator, the audit and all final choices are unchanged.

## Question

A creator could learn only that the readers solve most clues. Another could remember which readers had access to a full report. Do actual outcomes for each kind of clue improve puzzle choice beyond either simpler summary of the same guesses?

Use **30 and 31 December 2026**. Neither date appears in the ten practice editions, the five training rounds, the two follow-up comparisons or either possible set of finals. The example in the assignment is fictional. It supplies no news or estimates.

## Four ways to use one set of attempts

Start all four with the [same priors](policy.md). Use only actual attempts on the learning creator’s five training puzzles. Count a blank as a miss. Never count a skipped clue or a control play. Freeze the four sets of probabilities before collecting these two extra dates.

| Setting | Information used after training |
| --- | --- |
| Fixed | Keep the initial rates. |
| Overall | Use the same overall hit fraction for every group. |
| Access | Share a hit fraction across the two full-text groups and another across the three headline groups. |
| Five groups | Keep the actual learned rates, exactly as the final creator uses them. |

For a group with prior counts of *a* hits and *b* misses, let *n* be its number of real attempts. If the relevant pool had *H* hits in *N* attempts, the comparison rate is

```text
(a + n × H/N) / (a + b + n)
```

That keeps each group's own prior and the weight of the evidence fixed. For an empty group keep the initial rate. We use integer numerators and denominators to represent fractional shares exactly. These ratios are forecasts for comparison, never new observations. Pooling with just one group must recover that group's actual post-training probability.

## Rules fixed before collecting data

1. Verify the public registration and proof receipts for training and the follow-up. Use the final engine and the same archive eligibility, one-connection pacing and full reading rules. Save the frozen rate sets and their training fingerprint before requesting either index. Retain both editions, including all eligible distracting articles. If either cannot be built, report the failure without replacing its date.
2. Use grid search offsets 0 through 255 on each date. Include the standard reuse and fallback rules. At each of the **512 paired comparisons** select with seed 0 over every retained layout. All four choices must use the same search, stories and sample. Save the choice fingerprints for the complete schedule before the first reader plays.
3. Keep the three unchanged readers and their miss limits. Share deterministic plays for identical choices only within a paired comparison. Use the fast in-process practice runner. Keep scores, attempts, stops and trace fingerprints. Nothing updates. Count the actual reader executions separately from policy comparisons.
4. Measure the mean number of words outside five or six per reader. The primary comparison is **five groups minus access**, in words. A negative number favors keeping group-specific results. Also report comparisons with overall and fixed, joint success, both kinds of miss of the target, unattempted clues, unique choices and better, equal and worse outcomes. Publish both dates separately regardless of direction.
5. Rebuild every choice and replay every distinct selection for verification. Include the numerical benchmark records in [the log](../../benchmarks.json). These are only two more news dates. Many layouts on a date share stories, answers and even whole puzzles. They test sensitivity to the grid search and cannot establish typical performance on another month or with people.

Keep this study separate from the official five-update log, submission files and selection policy. No combination of these results can change a final choice.

## Reproduce or inspect

Open **Results → Evaluation → Two extra dates** to choose either day or both. Under **Compare forecasts and scores**, pick the alternative to compare with the five learned groups. The chart keeps one scale while switching dates. The score table counts a last-clue stop separately from an early exit. Links open the credited articles in News. These extra editions are searchable only with the verified study and cannot enter a practice or training job.

For the maintainer, run these commands in order from the repository root, after the training and follow-up proof receipts exist. The ordinary release needs none of them. Only `--prepare` uses the [pinned English parser](news.md) and contacts the publisher.

| Command | Checkpoint |
| --- | --- |
| `python -B -m tools.transfer_study --freeze` | Record the training digest and four sets of probabilities in `docs/build/transfer_freeze.json`. Commit this before reading either edition. |
| `python -B -m tools.transfer_study --prepare` | Read the two full news indexes, verify and retain the inputs. |
| `python -B -m tools.transfer_study --select` | Save `transfer_choices.json`. Its 512 ordered records bind the layout pool, the four decisions and each choice ID. Commit it before play. |
| `python -B -m tools.transfer_study --write` | Rebuild each scheduled choice and play the distinct choices. Recover completed comparisons from [benchmarks.json](benchmarks.md) on interruption. Save scores and summary in `transfer.json`. |
| `python -B -m tools.transfer_study --check` | Recompile and replay all comparisons with the saved editions, including every reader. Check counters, hashes and the published table. No network is needed. |

In the downloaded JSON, `rows` follows date then search offset. For any row `r` the learning scores are `r.boards[r.picks.groups].scores`. The order is sports, entertainment, current affairs. Replace `groups` with `access`, `overall` or `fixed` to inspect the matched alternatives. Each distinct board has its own reader trace digest. The stored score counts cover the selected decisions. They are separate from the additional work done when checking them.
