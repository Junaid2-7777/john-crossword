# Can a pre-dawn edition fill the grid?

At 05:15 IST only **20 December** supported the usual three-topic board.
Requiring every topic with a usable answer, with at least two topics, recovered
12 and 18 December within the usual limit of two blanks. On 19 December it
took five blanks. A 05:30 cutoff brought that down to two. The archive starts
on 11 December and its first retained story that day is at 13:45.

This is a retrospective construction check on five December 2026 development
editions. It uses no player attempts, scores or submission dates as inputs.
It cannot establish when a publisher actually made a story available.

## How the edition builder recovers

[Edition](../../engine/edition.py) first tries the normal layout search and
clue pool with all three topics and up to two blanks. Success returns that
pool and the original manifest format. A malformed input still raises an
error. A valid but empty search or pool takes the following route.

1. Keep every proposal from the original search. If at least two core topics
   have candidates, spend only the unused search nodes on one further pass
   with a floor of two core topics. This pass can propose twice the ordinary
   layout limit. Together both passes visit at most 50,000 nodes and propose
   at most 768 grids under the defaults.
2. Retain the greatest attainable number of core topics in those proposals.
   For that coverage, retain the smallest feasible blank cap from two
   through eight, then the fewest blanks taken from outside headlines.
   The two explicit name requests allowed include prompts asking what comes
   before or after part of a person's name. The limit of four personal clues
   still applies. The eligibility checks never relax evidence, connectivity,
   distinct events, distinct articles or exclusion of answers from clues.
3. Keep the highest-quality grid per answer set, then up to the original
   layout limit, 256 by default. The grid digest breaks quality ties.
   All three readers retain the same evidence access and stopping rules.
   All tiers are determined before sampling, forecasting or playing.

The additional `fallback` manifest field records the reason, candidate topics,
retry diagnostics, total nodes and proposal count. Its `tier` records the
number of missing core topics, blank limit and count of non-headline blanks.
The original search remains under `layout`. The [regression tests](../../tests/test_sparse.py)
include the original manifest, pool and choice digests on an unchanged
synthetic edition.

## Measured edition results

Across five dates, six cutoffs and three article budgets, **21 combinations
worked normally, 51 recovered and 18 lacked any articles**. All 18 empty
cases were on the 11th. The cutoffs were 04:00, 04:30, 05:00, 05:15, 05:30
and 07:00. Identical article sets shared a computation. Every recovered
edition could confine its blanks to headlines. No evaluation read a player's
results or built a production bank.

| December | Before IST | Core topics | Blank cap | Full grids | 100 per topic | 10 per topic | Nodes at full budget |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 12 | 05:15 | 2 | 2 | 19 | 19 | 7 | 2,479 |
| 18 | 05:15 | 2 | 2 | 81 | 81 | 52 | 5,489 |
| 19 | 05:15 | 2 | 5 | 103 | 103 | 103 | 24,496 |
| 19 | 05:30 | 2 | 2 | 19 | 19 | 20 | 12,195 |
| 19 | 07:00 | 3 | 2 | 63 | 63 | 71 | 16,358 |
| 20 | 05:15 | 3 | 2 | 147 | 147 | 147 | 22,781 |

The largest combined search used 24,496 nodes for a rescued edition and
37,369 for a normal edition. Measured construction time after bank compilation
was below 0.9 seconds per case in this single-process Python 3.14 run.
Changing a budget can change search order and the number of grids found.

For all 21 normal cases, the manifest matched the builder at `229d7c3`
with just the positional name rule applied to identical banks. The name rule
itself changed the pool digests in these cases because the digest includes
the recorded clue flags. At 05:15 it reduced the full-budget rescue pool on the 12th
from 62 grids to 19 and on the 18th from 105 to 81. No tested case changed
its topic or blank tier because of that rule.

## Early supply

Each cutoff is exclusive in IST. Rows combine **identical observations** at
the requested cutoffs of 04:00, 04:30, 05:00 and 05:15. Article counts are
in sports, entertainment, current affairs and other order. Answer counts
use the first three topics. Events count distinct event IDs in the compiled
bank. The next column counts events with at least one clue without a blank.
Eligible grids have at least one surviving clue combination under the usual
three-topic and two-blank limits. These counts come from a bounded search.

| December | Before | Articles | By topic | Answers | By topic | Events | With non-blank clue | Eligible grids |
| --- | --- | ---: | --- | ---: | --- | ---: | ---: | ---: |
| 11 | All four | 0 | 0/0/0/0 | 0 | 0/0/0 | 0 | 0 | 0 |
| 12 | 04:00 | 37 | 8/0/20/9 | 33 | 14/0/19 | 17 | 8 | 0 |
| 12 | 04:30 | 38 | 8/0/20/10 | 33 | 14/0/19 | 17 | 8 | 0 |
| 12 | 05:00, 05:15 | 39 | 8/0/21/10 | 33 | 14/0/19 | 17 | 8 | 0 |
| 18 | All four | 46 | 4/1/36/5 | 32 | 3/0/29 | 15 | 8 | 0 |
| 19 | 04:00 | 36 | 4/0/19/13 | 21 | 6/0/15 | 12 | 3 | 0 |
| 19 | 04:30 | 37 | 4/0/19/14 | 21 | 6/0/15 | 12 | 3 | 0 |
| 19 | 05:00, 05:15 | 42 | 4/0/20/18 | 21 | 6/0/15 | 12 | 3 | 0 |
| 20 | 04:00 | 29 | 9/1/10/9 | 18 | 12/1/5 | 9 | 6 | 113 |
| 20 | 04:30 | 30 | 9/1/11/9 | 20 | 12/1/7 | 10 | 7 | 147 |
| 20 | 05:00, 05:15 | 33 | 9/1/13/10 | 20 | 12/1/7 | 10 | 7 | 147 |

Both Saturdays, 12 and 19 December, lacked even one entertainment story at
05:15. The first entertainment report on the 12th arrived in the projection
at 07:24:12. Five such reports by noon yielded zero entertainment answers.
On the 18th the 01:22:11 television story also yielded none. A minimum article
count alone would miss all three failures.

## First successful three-topic searches

These times **include** every record tied at the indicated second. Each row
is the first surviving search in that day's projection.

| December | Through IST | Articles | Answers | Events | Eligible grids |
| --- | --- | ---: | ---: | ---: | ---: |
| 11 | 18:26:41 | 88 | 53 | 28 | 7 |
| 12 | 14:53:59 | 152 | 75 | 37 | 115 |
| 18 | 11:23:03 | 93 | 58 | 28 | 225 |
| 19 | 06:55:27 | 50 | 27 | 16 | 40 |
| 20 | 03:20:06 | 25 | 18 | 9 | 113 |

The first apparent success on the 11th is misleading. A public works
director general appointment supplied the sole entertainment event because
the classifier matched the word `director`. Excluding entertainment candidates
supported only by that signal moved the first success to 18:34:01, with a
streaming story and eight eligible grids. Ambiguous role words merit a
corroborating topic signal before sealing.

## Example grids under a fixed 256-proposal search

For a direct comparison, this smaller search required all core topics
represented in the **compiled bank**, with a minimum of two. It kept the
original labels and required eight distinct answers, articles and events
on a connected 9×9 grid. It preserved
the answer leakage checks, two name requests and four personal clues as
upper limits. A blank means a literal `___` in a clue. The headline-only
column excludes body-text blanks and still permits ordinary clues.

| December | Before IST | Fewest blanks found | Tested blank cap | Eligible grids | Headline-only grids | Example topic split | Crossings |
| --- | --- | ---: | ---: | ---: | ---: | --- | ---: |
| 12 | 05:15 | 2 | 2 | 24 | 18 | 4/0/4 | 7 |
| 18 | 05:15 | 1 | 2 | 113 | 49 | 1/0/7 | 8 |
| 19 | 05:15 | 5 | 5 | 152 | 75 | 2/0/6 | 7 |
| 19 | 05:30 | 2 | 2 | 17 | 15 | 3/0/5 | 7 |
| 20 | 05:15 | 1 | 2 | 147 | 147 | 3/1/4 | 7 |

Each example is the first returned grid attaining the minimum with any
blanks confined to headlines. In table order the zero-based layout indices
are 50, 0, 5, 5 and 0. The example on the 18th has one sports answer because
all three sports candidates came from a single event. A hard requirement of
two entries per topic would eliminate every board that morning.

With only three events offering a non-blank clue at 05:15 on the 19th,
**at least five blanks are mathematically necessary** for eight different
events. Five reports share the timestamp 05:25:35. At 05:30 there are 47
articles, 26 answers and 15 events, six offering non-blank clues. At 07:00
the usual three-topic rules already yield 63 grids for that day, while
12 and 18 December still lack an entertainment answer.

## Decision for an early snapshot

1. Fix the IST news date, index capture time, search budget and fallback
   order before looking at any new edition. If the schedule permits, 05:30
   offers a concrete advantage over 05:15 in this small sample. Two
   Saturdays cannot predict the supply on 2 January 2027.
2. With `D` distinct events offering non-blank clues, any cap below `8 - D`
   is impossible. That bound alone cannot guarantee a connected grid.
   The constructor checks for eight distinct events and enough topics in
   a connected component of answers linked by shared letters.
3. Keep the first feasible tier and record the reason for using it. If no
   tier works, record the failure. Never use adjacent-day stories, relabel
   an article, change the date or use player outcomes to decide which
   snapshot to retain.

## Clock and measurement details

All 1,525 retained records in the five sealed editions have equal publication
and update timestamps with `+05:30` offsets. [Edition validation](../../news/edition.py)
requires both the represented and IST dates to match the news date. The test
kept records from local midnight satisfying
`published_at <= updated_at < cutoff`. For 2 January 2027, the interval from
00:00 to 05:15 IST corresponds to 18:30 to 23:45 UTC on 1 January.

The indexes were retrieved on 1 January, after the five development dates.
The sealed edition's `retrieved_at` is the index retrieval time. It cannot
establish live availability of individual stories. Full-day deduplication
may have removed earlier reports. A later update cannot recreate the text
that existed at an earlier cutoff.

For a live snapshot, use a fresh [dated index](../../news/acquire.py) and
record its actual retrieval time. Finish fetching its listed pages within
the source's rate limits, log failures and exclude revisions after the
chosen cutoff unless an eligible earlier copy was captured. Refreshing
the index alone reuses existing cached pages. Use a fresh snapshot cache
or revalidate those pages. A capped or section-limited crawl cannot establish
coverage of the index.

The offline check loaded only the five sealed news and syntax pairs above.
For each cutoff it retained edition order, restricted the syntax map to the
surviving core articles and recomputed both in-memory digests. It rebuilt
and verified the [answer bank](../../creator/bank.py) for that subset so that
title frequencies, ambiguity, answer ownership and event clustering were
recomputed without later articles. For the first successful second, article
drafts gave a lower bound of one entertainment candidate, eight contributing
articles and six with a non-blank option. Every candidate timestamp from
that bound through the first success was checked using the rebuilt bank.

The [layout search](../../creator/layout.py) used seed 0, a limit of 256
layouts and 50,000 nodes. The usual counts use [pool eligibility](../../creator/policy.py)
before selection. The fixed-size comparison independently
[rescanned the grids](../../creator/validation.py) and enumerated clue choices
per layout. Search ordering or editorial changes can change the counts.
