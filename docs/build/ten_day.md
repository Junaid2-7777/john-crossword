# What changes after five learning rounds?

The [assignment](../contract.md) specifies five learning rounds. The creator can keep updating its five hit rates. In a group with `n` hits and misses including the priors, the next attempt has weight `1 / (n + 1)`. Skipped words add no evidence.

This separate test reuses the same ten practice dates, 11–20 December 2026, in every trial. The grid searches are correlated. These practice scores have no official standing and cannot establish the best training length for new dates.

Every trial starts with the original estimates. One creator learns from each of the first five puzzles. On day six A continues learning, B holds the day-five estimates, C starts learning again from the priors and D keeps the priors fixed. Only A and C update from then on, each from its own readers’ attempts.

## Matched outcomes

The target is five or six of eight for every reader. Distance counts words outside that range, averaged over readers. A joint success means all three reach the target on the same puzzle.

On days 7–10, continued learning lowered mean distance by 0.0055 words per reader relative to freezing after five updates.
On days 7–10, continued learning lowered mean distance by 0.0101 words per reader relative to starting over.

A and B choose the same puzzle on day six. So do C and D. The first extra update can affect day seven. B and D measure how the first five updates transfer from day six onward.

Differences subtract the second policy from the first. A negative distance change favours the first. Closer, tied and worse count pairs by the total distance across the three readers. Ties include unchanged puzzles.

| Days | Policies | Pairs | Changed puzzles | Closer | Tied | Worse | Distance Δ | Joint Δ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 7–10 | A − B | 1,024 | 189 | 39 | 954 | 31 | -0.0055 | +15 |
| 7–10 | A − C | 1,024 | 276 | 61 | 915 | 48 | -0.0101 | +7 |
| 6–10 | B − D | 1,280 | 1,280 | 1,205 | 59 | 16 | -1.0198 | +894 |

## Scores by policy

Below, in range and above count reader scores. Skipped words received no attempt.

| Days | Policy | Distance | Joint / puzzles | Below | In range | Above | Skipped words |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 7–10 | A · Continue | 0.1455 | 686 / 1,024 | 161 | 2,644 | 267 | 36 |
| 7–10 | B · Freeze after five | 0.1510 | 671 / 1,024 | 196 | 2,634 | 242 | 50 |
| 7–10 | C · Restart | 0.1556 | 679 / 1,024 | 135 | 2,621 | 316 | 32 |
| 7–10 | D · Keep priors | 1.1393 | 13 / 1,024 | 10 | 613 | 2,449 | 10 |
| 6–10 | A · Continue | 0.1216 | 923 / 1,280 | 180 | 3,392 | 268 | 44 |
| 6–10 | B · Freeze after five | 0.1260 | 908 / 1,280 | 215 | 3,382 | 243 | 58 |
| 6–10 | C · Restart | 0.3589 | 680 / 1,280 | 135 | 2,707 | 998 | 32 |
| 6–10 | D · Keep priors | 1.1458 | 14 / 1,280 | 10 | 699 | 3,131 | 10 |

## Differences by date

Each cell gives the change in mean distance followed by the change in joint successes.

| December | A − B | A − C | B − D |
| --- | --- | --- | --- |
| 16 | — | — | -1.1458 / +236 |
| 17 | +0.0052 / -2 | -0.0078 / +0 | -0.7070 / +38 |
| 18 | -0.0013 / +7 | +0.0065 / -1 | -1.1615 / +207 |
| 19 | +0.0117 / -5 | -0.0312 / +7 | -1.2448 / +217 |
| 20 | -0.0378 / +15 | -0.0078 / +1 | -0.8398 / +196 |

## How to reproduce the counts

One worker ran 256 trials with search offsets 0–255, one offset across all ten dates per trial. The registered engine used full news, every retained layout and selection seed zero. Each day it sealed all choices before play and shared identical plays only within that date and trial.

The 2,560 searches used 12 fallback pools and reused 0 base pools after failed refreshes. Readers played 12,822 times and made 102,339 attempts. Across all ten days there were 3,113 distinct dated puzzles and 2,827 distinct unordered answer sets.

Run `python -B -m tools.ten_day_study --check` to replay and compare both files. Use `--write` to regenerate them. The [JSON](ten_day.json) includes score histograms, search exceptions and one SHA-256 digest per offset covering all choices, observed plays and resulting states in date order.
