# Building and checking a 9×9 grid

See the [contract](../contract.md) and [construction research](../research/construction.md).
The constructor solves one day at a time. It receives evidence-backed answers
from the creator. It has no access to a reader, a score target or a learned state.

## Whole-word search

[The constructor](../../creator/layout.py) takes a list of uppercase answers
and approved clue variants. A union-find pass joins words that share at least
one letter. Each surviving component needs at least eight different words,
eight stories and eight event groups. The first pass also requires sports,
entertainment and current affairs. The [second pass](#second-pass-for-sparse-days)
can work with two of those topics.

Each bit of an integer represents either a candidate in a word set or a
position on the temporary board. The first word starts at the center of a
17×17 working area. A one-cell border keeps shifts inside a row. Each
placement must leave the occupied bounding box at most 9×9, so the first
word can end up anywhere in the finished grid.

1. Index possible answers by letter, length and offset. Track occupancy in
   the two directions separately.
2. Align a possible slot at its first existing crossing. Exclude parallel
   overlaps, touching ends and accidental perpendicular runs at every new
   cell. Intersect the indexed answer sets for all further crossings.
3. Exclude every answer from an already used article or event. When each
   remaining slot must add a new core topic to meet the pass's minimum,
   restrict the next choice to a topic still missing from the grid.
4. Rank each group of legal candidates for a slot and topic. A priority
   queue holds its best member and retrieves the next only if backtracking
   reaches it. Favor useful crossings, missing topics, strong clue options
   and answers that occur less often in previous grids.
5. Center complete boards. Independently rescan the finished grid and
   compare every span to the selected placements. Retain one result per
   unordered set of eight answers. A translation or a different ordering
   cannot inflate this count.

The layout score weights mean entry quality at 50%,
representation up to two entries per specialist topic at 15%, the fraction
of cross-topic intersections at 12%, crossings up to ten at 10%, words
crossed at least twice at 8%, and direction balance at 5%. Each entry's
quality combines the answer score (75%) and its best clue score (25%).
The [selection policy](policy.md#how-equal-forecasts-are-resolved) uses the
layout score later, when breaking ties between forecasts.

## Frame search within a pass

For 1–64 eligible candidates and at least 40 nodes, reserve one fifth
of the pass's budget up to 4,000 nodes for a frame search if free search
finds no solution.
Try the starter geometry stripped of all content, then 72 possible placements
and orientations of a variable-length eight-word chain. Each slot has a
domain of feasible answer and start pairs. Fill the smallest domain and
remove inconsistent choices from every remaining slot. At required crossings
the letters must agree. Other pairs must stay at least two cells apart in
Manhattan distance. The same independent scan applies to these results.

One node means trying a whole word in either search. Shape rejections are
reported separately and can exceed the node count. Seeds, node limits and
canonical input ordering make the entire return value reproducible. Timings
stay outside it. The cap, root quotas and rules against temporary extra runs
make this search incomplete. An empty bank calls for diagnostics or more
eligible same-day candidates. No outside dictionary can fill the gap.

## Second pass for sparse days

Even a valid grid may have no allowable set of clues. If the ordinary
pool is empty, the [edition builder](../../engine/edition.py) keeps the
first pass's proposals. With at least two core topics among the candidates
and at least eight unused nodes, it searches again with the original seed,
the remaining nodes and twice the original proposal limit. Both passes
together stay within the original node budget.

This pass requires at least two core topics. If every wording for an answer
uses a slot under the two-name or four-person limit, the search can rule out
that answer as soon as the relevant limit is full. It also prunes branches
with too few alternatives to finish the grid. Both free growth and frame
search apply these checks. The [edition example](edition.md#when-good-grids-leave-no-usable-clues)
shows how early pruning can recover a three-topic puzzle.

The [policy](policy.md#when-the-ordinary-pool-is-empty) checks all remaining
clue combinations across the available proposals, keeps the best attainable
topic coverage and fill-in limits, and restores the original layout cap.
The edition records this fallback in its manifest. If no combination
qualifies on the initial search, construction fails before any reader plays.
A later practice refresh can reuse the already validated pool for that same
news and reading budget. The manifest then records the failed search and
original seed under `reuse`.

## Independent validation

[The scanner](../../creator/validation.py) extracts horizontal runs with a regular
expression and vertical runs by transposing the grid. It rejects two-letter
fragments and uncovered cells, then checks orthogonal reachability. Sorting the
starts gives row-major numbering with a shared number for two runs that begin
at the same cell. The validator compares all five geometry fields by ID.

The validator checks source metadata, clue leakage, dates, field types and each
persona's attempt stream. It accepts arbitrary nonempty internal puzzle IDs and
restricts final artifacts to the three requested IDs. The ingestion and evidence
checks own the truth of each source. A structurally valid URL cannot establish
that the story exists.

## Build log · 1 January 2027 IST

These checks describe revision `1beea43`. The two rescue methods in this log
are the starter and chain frames. The later second pass has separate tests
for [group limits](../../tests/test_group_limits.py) and
[sparse editions](../../tests/test_sparse.py).

- 04:25 — Rescanned the fictional starter and accepted its complete three-play
  artifact with final ID checking enabled. The supplied checker remains unchanged.
- 04:26 — Added checks for premature exits, repeated words, guesses that
  contradict confirmed crossings and type confusion between booleans and integers.
- 04:29 — Exercised the first whole-word constructor on fictional pools from
  eight to 500 candidates. It found the original starter geometry independently.
- 04:31 — Exercised both rescue methods on their geometry fixtures. A separate
  case with only one shared letter position per word exhausts all eight roots.
- 04:33 — Ran 22 tests under Python 3.11 and 3.14. One synthetic pool yields
  256 distinct answer sets under overlapping article and event groupings.
  Each one passes both the organizer checker and the internal validator.
- 04:34 — Replaced eager enumeration of all fills with a queue of the best
  available choices by slot and topic. Measured again on fabricated pools.

## Step through construction

Open a saved **Replay → Grid search**. The eight steps are the actual order of placements on the branch that built this grid. The diagram uses the final centered coordinates throughout. Select an answer or use the arrow keys. A blue square marks a newly shared letter. Follow that crossing to revisit the earlier answer. Open **Source article** to review the evidence for the active word.

The [reconstruction](../../engine/placement.py) repeats the recorded search with its exact input, budget, article access and seed. A local observer tracks the node where the search placed each surviving answer. It runs on both ordinary growth and frame filling. When the algorithm abandons a branch, future steps replace only that branch’s placements. Gaps between visit numbers include other placements and can include other legal grids. The steps describe the constructor, whose order can differ completely from the order of a reader’s guesses.

The observer checks the selected choice, the source of any reused pool, the recorded search diagnostics and the final grid. A two-pass rescue reports visits within the pass that supplied the chosen layout. Reusing a search reports the original seed. A frame may fill temporarily disconnected slots before its final crossing. If the engine, candidate inputs or recorded diagnostics disagree, the endpoint rejects the reconstruction. It never writes a new experiment or edits the selection.

For a local result, `GET /api/runs/{run}/rounds/{number}/placements` returns the ordered clue IDs, one-based visits, search method, number of geometric layouts and binding hashes. Add `/control` before `/placements` for the paired board. Reopening a compact practice result also reconstructs the earlier rounds of its trial to recover the original selection.
