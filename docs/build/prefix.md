# Can a pre-dawn edition fill the grid?

**Yes on nine of ten practice dates at 04:30 IST, but only two met both
standard constraints.** All nine dates with news produced an eight-answer
grid. Only 16 and 20 December covered sports, entertainment and current
affairs with at most two fill-in clues. On the 11th the first retained
report was at 13:45 IST.

The 04:30, 04:45 and 04:50 projections contained exactly the same reports
on each date. If capture must fall in that interval, 04:30 gives the most
time to fetch and check the listed stories. This sample offers no evidence
that another 20 minutes improves coverage. It cannot predict the supply on
a live date.

## What changes with the cutoff?

Each row covers 11–20 December 2026 using every eligible report. A
**standard** grid (`clean`) has all three topics and at most two blanks.
A **relaxed** grid loses one topic, needs more blanks or both. The last
two columns overlap. **No grid** includes empty inputs and unsuccessful
bounded searches.

| Before IST | Standard | Relaxed | No grid | Two topics | More than two blanks |
| --- | ---: | ---: | ---: | ---: | ---: |
| 04:00 | 2 | 6 | 2 | 5 | 3 |
| 04:30 | 2 | 7 | 1 | 5 | 4 |
| 04:45 | 2 | 7 | 1 | 5 | 4 |
| 04:50 | 2 | 7 | 1 | 5 | 4 |
| 05:00 | 2 | 7 | 1 | 5 | 4 |
| 05:15 | 2 | 7 | 1 | 5 | 4 |
| 05:30 | 2 | 7 | 1 | 5 | 3 |
| 07:00 | 3 | 6 | 1 | 4 | 3 |

The 80 combinations of date and cutoff yield **17 standard, 54 relaxed
and 9 unsuccessful searches** across 37 distinct news subsets. Eight of
the nine failures are the same empty morning. The ninth is 13 December
at 04:00, when 38 reports and eight eligible events produced no legal grid.
The earlier five-date observation that all nonempty mornings worked
therefore holds from 04:30 here, but fails at 04:00.

## What was available before 04:45 IST?

The counts by topic follow sports, entertainment, current affairs and
then other for reports. Only the first three contribute answers. Events
count distinct news events supporting an answer. A definition means at
least one clue without `___`. A cap of two allows zero, one or two blanks.
A larger cap gives the fewest blanks found at the best topic coverage.
Grids count layouts with at least one legal wording.

| Dec | Reports | By topic | Answers | By topic | Events | With definition | Blank cap | Grids |
| --- | ---: | --- | ---: | --- | ---: | ---: | ---: | ---: |
| 11 | 0 | 0/0/0/0 | 0 | 0/0/0 | 0 | 0 | – | 0 |
| 12 | 38 | 9/0/21/8 | 36 | 17/0/19 | 18 | 9 | 2 | 6 |
| 13 | 40 | 10/1/16/13 | 14 | 8/1/5 | 9 | 3 | 6 | 1 |
| 14 | 34 | 15/0/13/6 | 29 | 21/0/8 | 13 | 4 | 5 | 24 |
| 15 | 50 | 12/5/26/7 | 26 | 19/0/7 | 11 | 7 | 2 | 2 |
| 16 | 32 | 6/1/18/7 | 23 | 9/2/12 | 15 | 13 | 2 | 184 |
| 17 | 45 | 10/1/24/10 | 33 | 17/3/13 | 14 | 6 | 4 | 11 |
| 18 | 46 | 4/1/36/5 | 30 | 3/0/27 | 14 | 8 | 2 | 79 |
| 19 | 37 | 4/0/20/13 | 24 | 6/0/18 | 13 | 4 | 4 | 71 |
| 20 | 30 | 11/1/12/6 | 20 | 12/1/7 | 10 | 7 | 2 | 142 |

- **Missing subjects.** On 12, 14 and 19 December there was no entertainment
  report. On the 15th and 18th six such reports together contributed no
  eligible answers. On the 18th all three sports answers came from one
  event, so requiring two sports entries would eliminate all 79 layouts.
- **Few alternatives.** On the 13th only one layout with one wording survived
  after 50,000 search nodes. It needs six blanks, three outside headlines.
  On the 15th two layouts survived, each needing one non-headline blank.
  The earlier claim that recovered editions could always use only headline
  blanks does not hold across the expanded sample.
- **Cost of distinct events.** If only `D` events offer a definition, at least
  `max(0, 8 - D)` blanks are unavoidable. On the 19th this forces four
  blanks. On the 17th the bound is two, but the best legal proposals need
  four. Crossings, clue conflicts and the personal-name limits still apply.
  Adding supported definitions from separate events can lower this bound.
- **Waiting longer.** On the 19th the cap falls to two at 05:30. Entertainment
  joins the grid by 07:00. On the 13th the 07:00 search still yielded one
  grid with five blanks. A later cutoff cannot guarantee a standard board.

## How to reproduce it

From the repository root, run `python -B -m tools.prefix_study --check`.
The [study](../../tools/prefix_study.py) needs Python 3.11 or later and the
ten local pairs of practice news and syntax files. It makes no network requests and
never invokes selection or a player. The [regression tests](../../tests/test_prefix_study.py)
cover the date guard, revision times, empty inputs, distinct events,
topic coverage, gap counts and the separation from play.

Use `python -B -m tools.prefix_study --write` to refresh the
[aggregate evidence](prefix_counts.json) after a deliberate editorial change.
The report records the edition and syntax digests for each day and lists
the exclusive cutoffs. Identical article sets on a date share one computation.
Repeated cutoffs tell us nothing about additional days.

1. Read only 11–20 December 2026. Check the publication and last revision dates
   in the source time zone and in IST. Keep a report only when
   `published_at <= updated_at < cutoff`. A report revised exactly at 04:45
   is absent from the 04:45 projection.
2. Preserve edition order and keep saved sentence and entity tags only for
   surviving reports. Recompile the [answer bank](../../creator/bank.py) in
   memory. Title frequencies, distinct events, ambiguous clues and answer
   ownership are recalculated using only the surviving text.
3. Use the [full edition builder](../../engine/edition.py) with search seed 0,
   256 retained layouts at most and a combined 50,000-node limit. Count
   surviving layouts and wording combinations before any forecast. Keep
   genuine input errors separate from a search that found no grid.

### What the editor can relax

The first pass requires all three specialist subjects and allows at most
two fill-in clues. If it finds no usable board, keep the original proposals
and spend any remaining search budget on a pass requiring at least two
subjects. Among all proposals the [editor](../../creator/policy.py)
first maximizes topic coverage, then minimizes the allowed number of blanks
starting at two, then favors headline blanks over blanks taken from the body.
It retains the strongest layout per answer set before applying the grid limit.

Every grid still requires eight distinct answers from eight separate events,
connected crossings, evidence in that day's text and no clue leaking an answer.
The cap on personal clues remains four, including corroborated person tags,
with at most two explicit name requests. All three readers retain their usual
reading rules even when no answer comes from their specialty.

## What can go wrong on a live date?

These are retrospective projections of already filtered and deduplicated
[AllIndia.news editions](../../data/README.md). A report posted later could
have displaced one that had been available earlier. A later revision cannot
recreate the exact text available before the cutoff. The publisher's timestamp
alone cannot show when the index first listed a story.

Fix the capture time and coverage rules before inspecting a new index. Record
the actual index retrieval time. Fetch every listed page at the permitted pace
and exclude revisions after the chosen cutoff. Rechecking an index while
reusing a previous page cache does not establish freshness. If the agreed
construction rules fail, record the failure. Avoid using the readers' scores,
adjacent-day news or relabeled stories to select a replacement.

## Revision log, 1 January 2027

- 07:16 IST. The first check under the revised topic and personal-name rules
  found seven eligible events on 16 December both before 04:45 and before
  07:00. That date was absent from the earlier five-date check.
- 07:20 IST. After adding service, offer and proposal rules, the same
  32 reports before 04:45 supplied 14 answers from ten events and 84
  standard grids. Six initial regression tests passed on Python 3.11 and 3.14.
- 07:28 IST. After the venue rules landed, the same reports yielded 23
  answers from 15 events and 184 standard grids. The full ten-date run took
  28.77 seconds on Python 3.14 and 27.04 seconds to reproduce on Python 3.11.
  The Windows peak working sets were about 61 and 59 MiB respectively.
  Each run used one Python process. No puzzle was selected or played.
- 07:29 IST. Added a consistency test for the published counts. All seven
  tests passed on both interpreters. Ruff passed lint and format checks.
