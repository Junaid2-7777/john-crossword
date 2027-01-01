# Did learning separate rates for different clues help?

On 30 and 31 December, keeping five rates brought the three readers **0.1823 words closer** to five or six solves than pooling the same outcomes by access to the news. The gain appeared on both dates. Only **17 of 512** learning choices put all three readers in range. Those successes came from six distinct puzzles, all on 31 December.

This was a separate test of how to use the 120 guesses from five training boards. The creator and the three official final puzzles receive no feedback from it. The [plan](transfer_plan.md) set the dates, comparison and scoring rule before collection.

## Four forecasts on the same search

For each search the four creators saw the same news and the same legal layouts. They could choose different words, crossings and clue wording. **Distance** is zero at five or six solves, one at four or seven, and two at three or eight. The table averages that distance over 1,536 reader scores per setting.

| How the creator uses the five training rounds | Mean distance | All three in range out of 512 | Below 5 | In range | Above 6 | Distinct puzzles |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Keep the initial rates | 0.6745 | 11 | 67 | 741 | 728 | 223 |
| Pool all outcomes | 0.5983 | 9 | 268 | 792 | 476 | 225 |
| Pool according to full article or headline access | 0.6478 | 9 | 158 | 728 | 650 | 226 |
| Keep all five learned rates | **0.4655** | **17** | 322 | 886 | 328 | 188 |

The five groups distinguish two kinds of full-article clue and three levels of headline support. The pooled alternatives retain each group's own starting counts and its number of observations. The [rate calculation](transfer_plan.md#four-ways-to-use-one-set-of-attempts) changes which observed hit fraction informs the estimate.

## The trade-off on each date

The planned comparison was five groups against two access levels. A win is a smaller mean distance across all three readers on one matched search. All columns use the same pairs, including identical selections.

| News date | Five groups | Access | Difference | Closer | Tied | Farther | Changed choice |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 30 Dec | 0.3789 | 0.6328 | −0.2539 | 165 | 77 | 14 | 256 |
| 31 Dec | 0.5521 | 0.6628 | −0.1107 | 60 | 175 | 21 | 174 |
| Both | 0.4655 | 0.6478 | −0.1823 | 225 | 252 | 35 | 430 |

Keeping five rates reduced scores above six from 650 to 328 and increased scores below five from 158 to 322. The price included 62 early exits and 64 untried entries, compared with 38 and 39 for the two access levels. Reaching a miss limit on the last answer counts as stopping but leaves nothing untried.

The next table breaks down the five-group outcomes after play. Each cell counts one reader's scores across 256 searches.

| News date | Reader | Below 5 | In range | Above 6 |
| --- | --- | ---: | ---: | ---: |
| 30 Dec | Sports | 0 | 253 | 3 |
| 30 Dec | Entertainment | 149 | 107 | 0 |
| 30 Dec | Current affairs | 0 | 117 | 139 |
| 31 Dec | Sports | 31 | 181 | 44 |
| 31 Dec | Entertainment | 140 | 116 | 0 |
| 31 Dec | Current affairs | 2 | 112 | 142 |

**Why no joint success on 30 December?** Exactly two readers were in range on 221 boards. On 114 of those, entertainment solved too few. On 104, current affairs solved too many. On three, sports solved too many. On the other 35 boards both entertainment and current affairs missed the target in opposite directions. None of the four settings placed all three in range on this date. The data cannot rule out a better layout or wording elsewhere.

## What the repetitions measure

The index sweeps covered 1,223 items and retained 615 full articles containing 166,826 body words. All 256 searches on 30 December and 67 searches on 31 December used the [fallback construction pass](geometry.md). The 512 searches returned 49,325 layouts including repeats. They generated 446 distinct sets of four choices. One set appeared 14 times.

Shared selections within the same search received just one set of reader plays. The run therefore required 4,740 actual reader sessions and 37,801 attempts. Counting each selection only once across all searches and settings leaves 654 distinct dated puzzles. The reported averages retain the scheduled weights. This tests how the choice changes across search offsets on **two dates**. It gives limited evidence about a different month or human play.

## Verify the comparison

1. The [rate commitment](transfer_freeze.json) reached [GitHub before collection](https://github.com/Junaid2-7777/john-crossword/commit/534020c49031255773f545761b543ab09c741e28). The [complete selection schedule](transfer_choices.json) reached [GitHub before play](https://github.com/Junaid2-7777/john-crossword/commit/efb5629a46e9be9ba7f90b047a6f94ad8060946c).
2. Run `python -B -m tools.transfer_study --check` to rebuild all choices and replay each distinct selection within every comparison. The [table](transfer.json) includes the four sets of estimates, score triples, hashes and scheduled counts.
3. In **Results → Evaluation → Two extra dates**, select a date and compare the trained creator with any alternative. The credited articles are available in News. The dates cannot enter a training or practice job.
