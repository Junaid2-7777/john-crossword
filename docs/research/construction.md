# Constructing eight interlocking news answers

**Recommendation.** Choose the words and their geometry together. Feed a deterministic search more than eight verified answer candidates. Grow a connected set of crossings, keep several legal alternatives and rank the completed puzzles with the creator's current difficulty estimates. A failed search should trigger more same-day candidates or more search, never generic fill.

## Why this layout problem is unusual

In the [sample](../../init/sample_puzzle.json), 46 answer letters occupy 39 cells. Across entries 3A and 7A each connect three Down entries. The seventh crossing completes a tree with four leaves. This was checked from the word coordinates and lengths, counting shared cells once. The [checker](../../init/check_puzzle.py) accepts that sparse shape. Fully checked letters, 180-degree symmetry and a fixed mask would all restrict the search beyond this brief.

An answer is a vertex and a shared cell is an edge. Each Across/Down pair can meet at most once. With eight connected entries we need at least seven edges. With four entries in each direction the upper bound is sixteen, and any more uneven split lowers it. These bounds are useful sanity checks. Even seven or more crossings cannot by themselves establish connectivity.

## What the research changes

### Selecting news and building grids

| Source | Finding | Implication for this assignment |
| --- | --- | --- |
| [Majima & Ishihara, CIKM 2023, §§3–5](https://arxiv.org/pdf/2308.04688) | Their 7×7 Japanese experiment used 40 specified block patterns, 2,006 news keywords and 449,895 Wikipedia candidates. Under a 300-second cap the generation rate was around 90% when the news target was below 60%. Higher targets were harder. | We need 100% same-day coverage. Their rates cannot be used as our reliability or timing estimates. Let the block pattern vary. Keep a reserve of eligible words. |
| [Esteche et al., CLEI 2017](https://www.clei.org/cleiej/index.php/cleiej/article/view/25), [full text, §§5–6](https://pdfs.semanticscholar.org/30d5/0285d96817e112e6e774019cde414cfe4270.pdf) | Their greedy Spanish-news constructor maintained consistent partial grids. About half the eventual entries came from external resources. The 73% figure measures precision of definition extraction. | Validate every partial placement. Forbid dictionary fillers even when they complete a beautiful grid. Measure usable clue yield and construction success separately. |
| [Agarwal & Joshi, 2020 preprint, §§3, 8–9](https://arxiv.org/pdf/2007.04663) | They study word-order sensitivity with an open diagram. Removing arbitrary words to escape a dead end can disconnect the grid or cycle. Resizing is another escape. | Try several seeds, deduplicate states and undo in reverse order. Translating a shape is safe. Growing past nine rows or columns is forbidden. |
| [Ginsberg et al., AAAI 1990, §§2–3](https://cdn.aaai.org/AAAI/1990/AAAI90-032.pdf) | For filling given frames, they tested choosing slots by remaining choices and ranking assignments by how many neighboring values survived. | Use a look-ahead preference when growing a grid. Use exact remaining-domain counts when slots are required in a fallback. An optional word that cannot currently fit is no reason to kill a partial grid. |
| [Harris & Forster, 1993, institutional abstract](https://research.bond.edu.au/en/publications/automation-of-the-crozzle/) | The Crozzle variant uses recursive search and two-step look-ahead to place words in an empty frame for points. | Scoring a partial shape can guide limited search. Our word count is fixed and additional intersections matter most when they help a difficult clue. |
| [Leng et al., CrossWordBench, abstract](https://arxiv.org/abs/2504.00043) and [project](https://github.com/SeanLeng1/CrossWordBench) | A controllable model benchmark varies prefilled letters and presentation format. | Record how many letters each player actually knew at each attempt. The number of possible crossings in the completed solution is only an upper bound. Start with no letters revealed. |

### Existing implementations and constructor guidance

- Michael Wehar's [Crossword Layout Generator](https://github.com/MichaelWehar/Crossword-Layout-Generator) scores connections, centrality, direction balance and length. Its [source](https://raw.githubusercontent.com/MichaelWehar/Crossword-Layout-Generator/master/layout_generator.js) starts with three times the longest answer as the side length, removes isolated words, trims the result and assigns numbers by iterating the result list. Even a nice result needs our own size, count, connectivity and row-major numbering checks. [Peterson & Wehar's Python project](https://github.com/MichaelWehar/Automatic-Crossword-Puzzle-Filling) illustrates the complementary task of filling a supplied diagram. These were inspected as references, with no code imported.
- [Harvard CS50's crossword exercise](https://cs50.harvard.edu/ai/projects/3/crossword/) expresses fixed slots as variables, with length, intersection and distinctness constraints. The official [Brian Yu transcript](https://cdn.cs50.net/ai/2020/spring/lectures/3/lang/en/lecture3.txt) for the [YouTube optimization lecture](https://www.youtube.com/watch?v=qK46ET1xk2A) explains why local consistency can still require search. Its discussion of AC-3, fewest remaining choices, degree tie-breaks and least restrictive values gives a recipe for the fallback below. Reviewed via the transcript.
- [Steven Morse's integer programming walkthrough](https://stmorse.github.io/journal/IP-Crossword-puzzles.html) shows how to equate crossing letters on fixed slots. Free placement would also need decisions about which cells are occupied, unintended runs and global connectivity. Start with a small direct search. Reconsider an exact optimization model only if the measured failure rate justifies it.
- [Chaturvasi's worked grid](https://www.crosswordunclued.com/2010/07/how-to-put-words-in-crossword-grid.html) shows why the position of a crossing letter changes the remaining options. [Roger Squires on his process, question 8](https://www.crosswordunclued.com/2011/11/interview-roger-squires.html) describes finding a workable clue before committing to a word. In our version, require at least one viable, evidenced clue per answer before ranking a finished puzzle.
- [Jerry Loh's agent experiment](https://jlohding.github.io/posts/crossword/) tries a guesser and a revision step for each clue, and acknowledges the limits of anecdotal comparison. Avoid repeatedly querying the evaluated player until a clue works. Decide among independently checked clue variants before play, using only earlier rounds to estimate difficulty.

### Patent documents

These are technical readings of selected US claims on Google Patents. Patent texts describe proposed mechanisms. They provide no experimental validation of this design. This review does not assess legal scope, status or clearance.

| Document | Specific mechanism | Decision |
| --- | --- | --- |
| [US10967248B2, claims 1–4](https://patents.google.com/patent/US10967248B2/en#claims) | A content-derived clue dictionary, random layouts screened by a model trained on historically successful and failed layouts, then fill and verification. Dependent claims add news, interests and scoring. | A layout predictor needs a history we lack. Check geometry directly. Learn the impact of clue and story choices from actual play. |
| [US5667438A, claims 1–3](https://patents.google.com/patent/US5667438A/en#claims) | For a predominantly open, densely intersecting template, track allowed letters per cell, propagate forced letters and undo contradictions. | Track candidate answers for eight slots in the fallback. A singleton can propagate to its neighbors. Sparse news grids make whole-answer choices easy to audit. |
| [US7210996B2, claims 1–3 and description](https://patents.google.com/patent/US7210996B2/en#claims) | The claims concern producing a document from a prepared questionnaire, with a freeform crossword as one form. The description discusses unwanted fragments and forcing isolated entries. | Reject accidental fragments and isolated entries. Source the inputs from dated stories. |
| [US8545299B2, claims 1–2 and 17–20](https://patents.google.com/patent/US8545299B2/en#claims) | A player requests another clue at a chosen level. Other claims consider selecting a topic and difficulty when building a puzzle. | Difficulty can vary while the answer and its geometry stay fixed. Lock one shared clue per entry and never change it during a play. |

## Proposed construction procedure

### 1. Reduce the pool without losing useful words

Group by normalized A–Z spelling of length 3–9. Keep supported source and clue alternatives under that key so the search cannot accidentally spend two slots on one spelling. Retain a range of lengths, common crossing letters and stories for each subject. Prefer distinct stories. Preserve shorter and less famous answers when each has a clear clue.

Build a letter index mapping each letter to every (answer, offset) containing it, including repeated occurrences. Join spellings that share a letter in a preliminary graph. If every connected component has fewer than eight spellings, an eight-word connected crossword is impossible in this pool. Expand the same-day pool. Passing this test only means that a search is worth trying.

### 2. Grow several connected alternatives

1. Use a bounded depth-first search. Give several high-quality starters a share of the expansion budget, including words with many potential neighbors and some long words. Start each Across at the origin. The whole shape can be transposed, so this choice keeps both eventual orientations available. Let coordinates go negative. Reject a bounding box wider or taller than nine. A fixed center can waste space on the one side that needs it.
2. Keep the letter and its Across and Down owners at each occupied cell. At an open crossing position, use the index to align each eligible unused answer perpendicular to its owner. Deduplicate moves with the same answer, direction and start. A single move can make several crossings.
3. Require every shared cell to match exactly, have a perpendicular owner and lack a parallel owner. Keep the cells immediately before and after the entire new word clear. At every newly occupied cell, ban occupied neighbors perpendicular to the new word. This conservative rule keeps each partial grid free of additional runs. At an existing crossing those perpendicular neighbors are expected. Diagonal contact is harmless.
4. Prioritize placements with several useful crossings, spare crossing positions, strong clues and stories missing from the current selection. Keep alternative moves. Roll back only the latest placement, including its ownership bits, and leave shared letters intact. Memoize partial layouts by sorted placements translated to a common upper-left origin. Include source choices in the key if they are bound during search.
5. At eight words, center the shape within a 9×9 array and fill the rest with `#`. Recompute the complete set of runs and their numbers from the array. Compare that set against the chosen placements. Reject extra runs, truncated entries, coverage gaps, discrepancies, disconnections and duplicate spellings. Then apply all clue and evidence checks at puzzle level.
6. Keep several valid answer sets and layouts. Track diversity by answer set as well as grid. Many translations of one puzzle teach us little. Use the same candidate bank for matched comparisons. Select the final grid and clue variants with the current creator policy, then commit that choice before the player's first move.

**What is exact?** Every accepted puzzle must satisfy all final checks. Discovery is heuristic. Bounded search, limited seeds and insisting each intermediate layout have no extra runs can miss a feasible final grid. Even unlimited search with that last rule can miss a dense layout that needs simultaneous word insertions. Log an exhausted budget separately from a proof of impossibility. Count search nodes for reproducibility. Record elapsed time separately.

### 3. Keep a finite fallback

If free search stalls, try the starter's **shape only**, with all letters, sources, clues and plays discarded. It needs three five-letter, four six-letter and one seven-letter answer. Drop that shape immediately if the pool lacks the required counts. Also try a family that accepts variable lengths, including short answers.

For this family, choose four Across rows spaced two apart and four Down columns spaced two apart. The first row and first column can each be 1, 2 or 3. Let A1 to A4 mean these rows in order, and D1 to D4 the columns. These are internal labels. Require this path of intersections.

```text
D1 — A1 — D2 — A2 — D3 — A3 — D4 — A4
```

Try both reflections independently and optional transposition of the geometry. That gives at most 72 combinations of origins and orientations before deduplication. Keep answers readable left-to-right or top-to-bottom in every version.

Each slot's possible values are pairs of (eligible answer, start position) that fit the line and cover all mandatory intersections. At a required crossing, each candidate must agree with a candidate on the opposite slot. For every other Across/Down pair, require a minimum Manhattan distance of two between their occupied cells. This prevents extra intersections, touching ends and stray two-letter runs. Parallel lines already have a gap. Require all eight spellings to differ.

Use AC-3 to remove candidates with no compatible neighbor, then branch on the slot with fewest remaining values, breaking ties by most unassigned neighbors. Try values preserving the most options first. Propagate after each decision and restore deleted choices on backtracking. A completely exhausted finite search proves failure only for the attempted shapes and pool. A capped search proves less. If both methods fail, widen the same-day pool within the declared budget and retry deterministically. Return a diagnostic if still blocked. Never relax the date, source, answer count or crossing checks.

### A regression case for the fallback

This **synthetic geometry fixture** uses four-letter words so a shared start, a chain of seven crossings and two empty rows are easy to inspect. It has no news provenance and must stay out of training and finals.

```text
TEAM#####
I#P#I####
M#EASY###
E#X#L#S##
####ECHO#
######I##
#####OPAL
#########
#########
```

The row-major output is 1A TEAM, 1D TIME, 2D APEX, 3D ISLE, 4A EASY, 5D SHIP, 6A ECHO and 7A OPAL. The grid occupies 25 cells. Setting row 2, column 7 to Z introduces a disconnected letter. A different useful negative test is to extend every word blindly to five letters. With Across starts in columns (1, 3, 5, 5) and Down starts in rows (1, 1, 2, 4) on the same odd-numbered lines, there are still seven intended crossings but also three illegal orthogonal contacts.

## How to decide if it works

- **Geometry tests.** Rescan the starter and the synthetic fixture. Test an end-to-end concatenation, an accidental side run, a legitimate diagonal contact, conflicting shared letters, a second owner in the same direction, an oversized bounding box, duplicate spelling with different clues, shared numbering, translation, transposition and rollback at a double crossing. Reject a pool of eight isolated spellings before search.
- **Search comparison.** On development fixtures only, compare first-fit greedy placement, bounded backtracking and fallback rescue using identical pools. Vary pool size and the fraction of short words. Report valid-grid rate per pool, distinct answer sets, nodes to first valid result, time, fallback usage and reasons for failure. Repeating one pool across seeds tests search stability. It does not increase the number of independent news days.
- **Playability.** Between otherwise comparable layouts, prefer harder answers crossed by approachable clues. Avoid pairing two obscure names on an ambiguous letter. Track the number of hard answers with only one crossing, cross-topic edges and stories represented. Analyze actual support from earlier confirmed letters after play. Treat these design preferences as hypotheses. The checker and the cited papers do not measure enjoyment here.

## Research trail

All entries below are from 1 January 2027 IST. Measurements cover the starter and synthetic geometry only.

| Time | Check | Decision |
| --- | --- | --- |
| 03:00 | Compared the starter's seven intersections to the maximal-run scan. Read the Nikkei news study and the free-layout study. | Avoid a fixed diagram as the sole construction path. |
| 03:00 | Read the claims for news-derived layout prediction, letter propagation, themed questionnaire output and alternate clues. | Keep geometry checks deterministic. Reserve learning for player difficulty. |
| 03:01 | Inspected layout generator source, a fixed-template Python project, the Harvard transcript, constructors' guides and the Spanish news paper. | Separate word selection, geometry, clue quality and difficulty. Checkers must rescan the finished grid. |
| 03:02 | Compared the benchmark's abstract and project to our no-prefill rule. Checked three hand-designed staircase shapes by counting crossings and detecting side contacts. | Four- and three-letter shapes worked. The attempted five-letter extension created three illegal contacts despite having the right seven crossings. |
| 03:03 | Ran the four-letter geometry through the original checker in memory with plays intentionally omitted. Added a lone letter, then discarded the in-memory changes. | The first probe gave only the missing-plays message. The second also flagged disconnection. This is a grid check only. |
| 03:04 | Recounted all row and column runs from the written fixture, checked local links and compared fallback length requirements to the JSON. | Eight four-letter runs and 25 occupied cells as expected. News-only search performance remains unmeasured. |
