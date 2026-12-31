# How much news and how many rounds?

**Use the full daily index and test a much larger reading pool. Keep the official learning run at five rounds.** The [brief](../../init/dubdub%20AI%20intern%20assignment%20-%20crossword%20engine.pdf) specifies one automatic five-day sequence followed by three unseen days. It does not specify a ten-article quota. Ten per topic was a cheap way to check ingestion and ambiguity before committing to thousands of page fetches. Keep that size as the small control.

## What the larger sample buys

On 1 January 2027 we checked ten [AllIndia.news original-story indexes](https://allindia.news/news/) for 11–20 December. Using the [same title-token proxy](news.md), compare the first ten titles per group with all titles in the five named sections. The groups are the two sports sections, Entertainment, and Business plus Tech. The wider index also includes politics, regional reporting and other subjects for later classification.

| Dec 2026 | All URLs | Sports | Entertainment | Business + Tech | Distinct strings, small → full groups |
| --- | ---: | ---: | ---: | ---: | ---: |
| 11 | 708 | 113 | 9 | 203 | 91 → 559 |
| 12 | 587 | 104 | 13 | 149 | 83 → 480 |
| 13 | 528 | 110 | 7 | 119 | 59 → 394 |
| 14 | 569 | 110 | 13 | 149 | 78 → 485 |
| 15 | 656 | 107 | 17 | 179 | 84 → 537 |
| 16 | 632 | 117 | 19 | 164 | 67 → 502 |
| 17 | 701 | 123 | 18 | 205 | 75 → 638 |
| 18 | 601 | 97 | 15 | 171 | 101 → 542 |
| 19 | 566 | 110 | 13 | 144 | 73 → 519 |
| 20 | 428 | 88 | 18 | 96 | 72 → 409 |
| **Totals** | **5,976** | **1,079** | **142** | **1,579** | **783 → 5,065** |

There were 5,976 distinct links across dates. The five sections contributed 2,800 titles versus 296 in the small sample. Summing distinct strings **within each day** gives 6.47 times as many leads. A common name may count on several days. These are raw leads, before verifying full text, rights, grammar, sensitivity, topic, clue quality or geometry. On two days even ten Entertainment articles were unavailable in that section. A full-index scan with a diversity check is preferable to a uniform cap.

## Larger development experiment

1. **Acquire once.** Process every dated index entry. Prioritize full stories for all relevant events and retain all eligible items when practical. Verify each article before admitting it to the reading set. Reuse snapshots across experiments. Use the [publisher's scope and credit requirements](https://allindia.news/license/). Prefer a permitted bulk export if available. Pace requests and respect server feedback. Never mistake an index summary for a full story.
2. **Compare scale.** On development dates, benchmark the original small set, up to 100 articles, and all qualified articles, using nested selections and the same topic classification. First hold the puzzle constant to measure extra distractors. Then let the creator choose among more stories to measure the added value of variety. Within each comparison give all policies identical news access and keep each persona's full-text restrictions. Compare grounded variants, valid grids, ambiguity, solve distributions, runtime and model calls. Promote the large setting if it improves tradeoffs without hurting factuality or fairness. Freeze the final choice before 21 Dec data enters training.
3. **Spend computation on choices.** Index full bodies locally. Extract spans and facts once. Draft and cache two or more clue options for the most promising answers across subjects. Start with 100 supported answers and 256 diverse layouts as targets. Two variants on each of eight slots permit up to 65,536 combinations at that layout cap. These are cheap forecasts, not player interactions. Measure unique answer sets and eligible variants. Do not run the model again for every grid.
4. **Play many development sequences.** Target 500 five-round rehearsals, 250 on 11–15 Dec and 250 on 16–20 Dec. Vary the eligible candidate subsets with predetermined seeds. Start each sequence from identical priors. Each day select one puzzle before observing play, run the three readers and update from that selection alone. Pair the frozen comparator on the same subset. Reuse identical deterministic traces and count duplicates separately. This gives 2,500 adaptive puzzle selections and up to 7,500 fresh persona plays before controls. There are still just **ten dates**. Both blocks are development data. Rehearsing the exact same deterministic sequence adds nothing.
5. **Learn from the extra trials.** Compare the four-rate baseline with a model that distinguishes whether the key fact is in the headline, and test whether clue variants meaningfully change the reader's choices. Track unique decisions, per-day mean distance from the target, worst persona, all-three successes, abandonment and evidence quality. Select and disclose a fixed algorithm on development. Keep the starting count pairs explicit. Compare any pre-fitted model separately. Reset learned state before the official five updates. Development trials must never be mixed into the official log.
6. **Protect the test.** Preserve 21–25 Dec for the official sequence, 26–27 Dec for an independent frozen comparison and 28–29 Dec plus 2 Jan for finals under the assumed send date. No candidate sampling after scores, no reruns for favorable outcomes. Use the same full reading rule for official and control plays. Keep the maximum viable scale from the practice benchmark within the deadline. Report actual counts and incomplete experiments.

## More genuinely different days

[CommonsWire v0.3.0](https://huggingface.co/datasets/obadakr/commonswire/blob/v0.3.0/README.md) reports **157,673 English full-text articles**. The [paper](https://arxiv.org/abs/2612.05772) describes per-row rights and corrections. This is a candidate for a separate historical benchmark. AllIndia.news [dates its original stories to 11 December 2026 onward](https://allindia.news/license/), so it cannot by itself give us hundreds of past editions of that type.

We streamed the pinned [metadata index](https://huggingface.co/datasets/obadakr/commonswire/blob/v0.3.0/index.csv) in memory. Across nine source IDs (`wikinews_en`, `360info`, `thepublicrecord`, `balkandiskurs`, `factly`, `altnews`, `globalvoices`, `scidevnet`, `africasacountry`), deduplication by content hash gave 162,205 records on 8,299 IST dates. Of these, 1,686 dates had at least 30 records, only 18 such dates from 2020 onward. **This source-ID subset is mixed-language.** The CSV has no language field. It cannot establish how many dates have enough English sports, entertainment and current affairs. A skew toward older news limits relevance to current readers.

Before using any historical day, filter the full rows by language, credible timestamp, reuse terms, current withdrawal list, distinct events and coverage of all three subjects. Count qualifying dates before setting a historical training budget. If enough survive, run non-overlapping five-date blocks and report performance by block and source. Treat that as stronger evidence of transfer than seed variation alone. No historical article bodies were downloaded in this scale check.
