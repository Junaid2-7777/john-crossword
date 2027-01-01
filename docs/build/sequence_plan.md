# How much does each additional update help on the same news?

Planned at 15:27 IST on 1 January 2027, after the [practice breakdown](breakdown.md) and before running this comparison or seeing any formal puzzle. The first registered training edition is still downloading. This test uses **only** 11–20 December. It cannot change any registered input, choice, score or update.

## Why another comparison?

In each [practice block](scale.md) a date always occupies the same round. Perhaps a later edition just has a better selection of clues. A comparison of later scores with earlier ones mixes up that difference with the opportunity to learn. The matched fixed creator helps, but the size of an update’s effect can still depend on the date.

Hold the day we score constant. Give the creator zero, one, two, three, four or five earlier opportunities to update on other practice days. Use every assignment of distinct dates to these positions. This deliberately permits out-of-calendar order. It measures the effect of exposure within the ten saved dates. It cannot forecast what will happen on a new date.

## Schedule fixed in advance

- Use the registered engine, original priors, the full eligible reading editions, layout seed and search offset zero, selection seed zero and **every retained layout**. Use the same puzzle options for a date in every position. Make no selections using scores.
- Take all ordered choices of five different training dates from ten. There are 10 × 9 × 8 × 7 × 6 = **30,240**. For each training sequence use each of its five remaining dates as a test, for **151,200 schedules**. Every date is held out of that schedule’s training equally often.
- Start from the original rates. After each training date, update only from the actual attempted slots on the chosen puzzle. Keep the original topic restrictions, fixed reader ranking, crossing feedback and miss limits. The test day can never update that schedule's training state.
- At zero through five updates, choose a puzzle for the same test date using that checkpoint. This gives six matched scores per schedule, **907,200 scored positions**. Zero is the fixed creator. The six scores can even be identical. Include every case.
- Equivalent prefixes have the same state. Compute each ordered prefix and next date once, in order of prefix length then lexicographic date order. For a depth of *k* updates this requires the ordered sequences of length *k + 1*. Across the six depths that is 10 + 90 + 720 + 5,040 + 30,240 + 151,200 = **187,300 positions**. Unused future training dates supply no information. At each depth count each position once per possible continuation to five training dates, with the test date always excluded. Verify the weighted totals independently against direct iteration over all schedules.
- Within a date, a repeated creator state can reuse the verified selection. The same dated grid, clues, answers, reading and readers always give the same plays. Share computed reader results for identical puzzles, as in practice. Record the number of distinct puzzles, actual reader executions and attempted slots separately. Reuse supplies no new observations to a schedule.

## Measures

The primary result is the mean distance in words outside five or six per reader **after five updates compared with zero**. Lower is better. Report every intermediate step, including deterioration. Pair each result with the previous step on the same schedule. Count choices changed, closer, tied and worse, joint success, both kinds of miss, and untried entries. Show each scoring date and each reader separately. For a single reader success means that reader reached five or six.

At five updates, group schedules by the held-out date and the **set** of training dates. There are 1,260 groups of 120 training orders each. Report how often changing only training order changes the chosen puzzle, its score triplet or the all-three outcome. Record the average and maximum range in mean distance over these orders. Do not recommend a favourable order. All of these are deterministic comparisons over reused news with one fixed grid search per date. No group count, repeated score or order count is a sample of independent news days.

Save the complete position sequence, distinct puzzle outcomes and trace fingerprints in the [benchmark history](benchmarks.md). Recount from the saved table and independently repeat the full selection, feedback and reader play before drawing conclusions. The [ten-day test](ten_day.md) asks about continuing in calendar order on varying searches. The [formal evaluation](release.md) remains chronological and separate.
