# One edition from sources to attempts

[Edition](../../engine/edition.py) connects a verified news file and its approved clue
bank to the [layout search](geometry.md), [selection policy](policy.md) and
[blind players](player.md). It owns one day's article set and its fixed pool of boards.
The caller schedules dates, stores results and decides when a learning update is allowed.
Playing a puzzle alone leaves all five learned rates unchanged.

## Reproduce a choice

The file loader reads a local news pack, then loads the bank bound to that pack. The
constructor also accepts in-memory dictionaries for tests. Its checks complement the
file loaders, which verify the content digests.

```python
from creator.policy import initial_state
from engine.edition import load

edition = load("2026-12-18")
choice = edition.select(initial_state(), seed=7, sample_size=32)
result = edition.play(choice, puzzle_id="practice-1")
```

This example requires both local files for that practice day. No data is fetched by the
reader. To exercise the same path on entirely invented inputs without files, run
`python -m unittest tests.test_engine_edition -v`.

Each candidate must refer to one of the day's stories and agree with its topic. The engine
independently locates the answer as a whole eligible word in both headline and body using
the reader's token grammar. If the bank supplies span offsets, both spans must match.
These checks prove the text contains the answer. Editorial review still has to verify
that the clue describes it accurately.

## Which stories are included

The default `full` setting keeps every accepted story from all four topics and every
candidate. The optional `10` and `100` rehearsals cap each topic separately. A topic
with fewer stories contributes everything it has. There is no repetition or borrowing
between topics. The two capped sets use the same order, so the smaller one is nested.

To keep small editions playable, stories with approved answers take priority. Their
score is the best candidate quality plus one fifth of the runner-up's quality, or zero
extra for a single candidate. Ties and stories without candidates use a deterministic
hash of date, topic and article ID. Only selected stories can supply candidates or be
read by a player. Stories outside the chosen eight still act as distractors. Every
reader sees the same set of headlines.

This editorial preference makes the small editions richer in usable stories than a
uniform sample. Comparing budgets measures the combined effect of that selection and
the amount of news. Full editions apply no such ranking. The engine raises a clear
failure when the search cannot build a legal puzzle within the selected limits.

## What is retained

| Record | Evidence |
| --- | --- |
| Manifest | Edition and bank digests, day, budget, ordered article IDs, counts, candidate answers, layout seed and limits, search and pool statistics, pool digest and a digest of this record |
| Selection | Manifest and edition digests, full input state, sample seed and size, sampled pool identity, chosen grid, exact clue variants, forecasts and runner-up summary |
| Puzzle | Only the assignment fields, the original article title, URL and publication date for each word, and the three ordered attempt streams |
| Audits and metrics | Separate reader evidence and replay details, solved counts, target distances, stops, blanks and pre-update prediction errors |

Before any guesses, the engine recomputes the selection from the supplied checkpoint,
seed and sample size, then compares the complete canonical JSON. This rejects edits to
slots, clues, source IDs or forecasts. It also catches a choice supplied from another
budget, even when the eight answers are identical. No timing fields enter the manifest.

Each persona's masked board hash must match an independently projected board. The
referee completes all three plays before any traces are attached to the puzzle. An
optional `on_attempt(persona, attempt)` receives a copy for live display. The result
passes the internal grid and trace validator before it is returned. IDs beginning with
`final-` also receive the strict final-ID check.

The default launches a fresh process per reader. Development calls with
`isolated=False` reuse one read-only news index per reader and edition. Both paths create
new rankings, guesses and referee state for every puzzle.

## Build log · 1 January 2027 IST

- 04:34. Exercised two construction seeds on an in-memory eight-story fixture. Both
  three-persona results passed the supplied checker.
- 04:36. All ten edition tests and fifteen reader tests passed on Python 3.11. The
  suites also passed separately on Python 3.14. Tests cover exact source offsets, a
  424-story invented edition at all three budgets, altered choices, cross-process
  agreement, strict final IDs and independent result validation.

## When good grids leave no usable clues

On the revised 17 December practice edition, the ten-per-topic cap yielded 62 candidate answers. Of those, 47 denoted people. The geometric search could fill the grid, but its first 256 proposals and all 512 proposals in the spare search failed the clue rules. Stopping after 6,835 nodes would have omitted that day.

The standard search is unchanged. In the second pass, [the editor](../../creator/policy.py) groups answers that **necessarily** use one of the four slots for people, or one of the two explicit name requests. A possible alternative phrasing is enough to keep an answer out of that group. [Construction](../../creator/layout.py) uses these groups to rule out a fifth person or third name request before trying a crossing. A partial grid also fails when too few alternatives remain to fill its slots. The ordinary checks still run on every complete proposal.

This produced 24 eligible answer sets on the same day with the same inputs, 50,000 total nodes and the original seed. All three subjects and the two-gap limit survived. The rescue appears in the public manifest. [Synthetic tests](../../tests/test_group_limits.py) exercise both search paths, ambiguous variants, order independence, cases that cannot be filled and the budget limit. No reader is called during construction.
