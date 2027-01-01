# The blind player and referee

The key stays with [the referee](../../solver/referee.py). [The player](../../solver/reader.py)
is a standalone standard-library script. It has no creator imports, player history, persona
name, round number or target score. A board with strong evidence can yield eight hits.

## What crosses the pipe

1. The referee replaces every open cell with a dot. It derives each length from the mask
   and orders slots numerically with Across first. Each includes only ID, row, column,
   direction, length and clue.
2. Every headline in the edition goes into the reading bundle. Only matching topics bring
   their complete body text. The three topic matches are sports, entertainment and current
   affairs. Everyone gets just headlines for other stories. Sorting uses visible strings
   alone. The board and the complete projected input each receive a SHA-256 digest over
   compact, sorted-key UTF-8 JSON.
3. Each official play launches a fresh Python process with isolation flags, a temporary
   working directory, a minimal environment and a 90-second watchdog. An audit hook denies
   file opens, network and process calls after startup. This protects a fixed trusted script
   from accidental access. It provides no OS sandbox for running untrusted code.
4. After one input line with the masked board and reading, each turn has a single submitted
   action. The referee independently checks the slot, untried status, length, pattern and
   explanation, records it and returns only two booleans, `hit` and `stop`. Invalid replies
   or early exits fail the play. Only correct guesses contribute crossing letters.
5. Blanks count as misses. A hit resets the streak. Sports, entertainment and current
   affairs stop on 3, 4 and 6 consecutive misses respectively, even on the last slot.
   Otherwise, attempting all eight completes the game.

The submitted JSON contains the ordered word IDs and guesses, solved total, persona and
give-up flag. A separate audit stores hashes, headline and body counts and each attempt's
pre-guess pattern, score, margin, reason, permitted evidence excerpt, alternatives, result
and streak. For a blank, alternatives begin with the candidate that fell short. An optional
callback receives a copy after each commitment.

## How a guess is made

The [worked example](../research/player-and-clues.md#a-fictional-example-from-source-to-guess)
is covered by [numerical tests](../../tests/test_player.py). The player indexes headlines
and individual sentences after projection. It recognizes whole ASCII words of 3–9 letters,
ignores function words and strips English possessives. The public `candidate_spans(text)`
helper yields uppercase spellings with half-open character offsets. A spelling contained in
the clue after the supplied checker's punctuation removal is discarded.

Each distinct clue term has weight `1 + log((1 + units) / (1 + matching units))`.
The score adds 60% weighted coverage in the unit, 25% coverage within three tokens of
the candidate, 10% for initial capitalization and 5% for a headline. The best occurrence
of each spelling competes. Confirmed letters filter candidates before calculating the lead.
An ordinary guess needs at least two shared terms, or one with a confirmed letter, a score
of at least 0.35 and a lead of at least 0.05. Scores describe evidence strength. They are
uncalibrated as probabilities.

Fully crossed entries go first and receive score and margin 1 by convention. Otherwise
the largest lead wins, then the best score, most remaining neighbors and earliest slot.
If nothing qualifies, the next canonical slot receives a blank. Exact lookup can overvalue
verbatim clues, fail on paraphrases and reward capitalization at sentence starts. The
reader has no general knowledge, reasoning about events or simulated fatigue.

## Trace a guess back to the news

In **Replay**, choose a reader and an attempt, then **Inspect guess → Explain
match**. Move the slider through the saved candidates and up to three leading
words ruled out by crossings. A rank counts all matching words **before** the
pattern filter. The score breakdown uses the entire headline or sentence. The
excerpt shows at most 144 characters. Open the source in News to read the rest.

The [inspector](../../engine/ranking.py) rebuilds the ranking from the exact
masked view and checks it against the recorded move before looking up article
IDs. Two reports can look identical to a reader, for example when they have the
same headline and the reader cannot see either body. In that case the inspector
lists every possible source and labels the attribution uncertain. An editor's
source and the reader's strongest evidence can also be different articles.

## Why the best match can be blank

In the [second training puzzle](training.md#why-one-word-changed), inspect the sports
reader’s sixth attempt. Its reading set contained 1,125 text units. It found 83
distinct seven-letter candidates for 1 Down. The crossing pattern `.O.....` ruled
out 75, including the initial leader, TRIBECA. The next candidate, VOYAGER, fit.
The best evidence came from a **different headline** from the one the editor used.
The sports reader matched only the term “OpenAI”.

| Contribution to VOYAGER | Score |
| --- | ---: |
| Share of weighted clue terms in the headline, multiplied by 0.60 | 0.106680 |
| Share within three tokens of the name, multiplied by 0.25 | 0.044450 |
| Headline bonus | 0.050000 |
| Initial capital | 0.100000 |
| Total, rounded | 0.301130 |

The 0.084 lead cleared the 0.05 minimum. The score fell below 0.35, so the reader
abstained even with the correct word ranked first. The current affairs reader
could read the article, matched five terms in a sentence and answered correctly.

There is a limitation in the frozen [tokenizer](../../solver/reader.py).
It treats the printed gap `___` as a term. No text unit matched it here.
It still contributed 8.026 of 37.346 total term weight, about 21.5%. That
reduces the share available to actual words. Across the ten training and control
boards the gap appeared in 60 of 240 attempts, matched zero reading units and
accounted for 15.4% of term weight on average in those 60 cases. The reader
abstained on four. Those counts cannot establish which outcomes would change.
This observation came after registration and play. The same tokenizer and
thresholds apply to all reported comparisons. Removing the gap in a later
experiment would require reevaluating candidates, margins, order and crossings.

The [explanation code](../../engine/ranking.py) checks the masked board and
reading fingerprints, reconstructs confirmed letters, and verifies the ranked
decision against the recorded guess, evidence and alternatives. It locates
text in the actual permitted headlines and sentences, including sources outside
the crossword. When identical projected stories cannot be distinguished, it
keeps all matching article IDs. A 144-character excerpt can omit terms from
the full sentence. Source offsets count Unicode characters.

Across both sides of the five training rounds, 217 of 240 attempts had
at least one compatible candidate. In 32 of those a crossing excluded the
original leader. In 24 the strongest compatible match came from another
article. The [benchmark record](../../benchmarks.json) includes the check
of all 1,062 displayed candidate and exclusion spans. This recount adds
no player sessions.

## Development checks

Run `python -m unittest tests.test_player -v` for the invented fixtures. The tests
cover hidden fields, changing off-topic text, input reordering, fresh processes, hit-only
crossings, wrong guesses, terminal streaks and the original checker.

For repeated development runs, `prepare(articles, persona).play(puzzle)` retains only
immutable permitted text and its read-only index. Each call builds new rankings and
starts with no letters. This trades process isolation for speed. Official runs use
`play(puzzle, articles, persona)` with its default isolated process.

The optional benchmark uses the local 18 December 2026 AllIndia.news practice edition
only. After loading that edition, run the following from the repository root.

    python -c "from tests.test_player import practice_probe; practice_probe()"

We masked the first qualifying headline word also found in a body sentence per core-topic
story. Both masks needed at least four remaining content terms and no spelling leak. Of
324 stories, 256 qualified. Each had one specialist and two other readers. Each query was
scored independently with no crossing letters. These are literal text retrieval tests,
separate from the constructed puzzles and from any learning or final scores.

| Clue source | Access to this story | Correct | Wrong | Blank |
| --- | --- | ---: | ---: | ---: |
| Headline | Full | 256 | 0 | 0 |
| Headline | Headline only | 512 | 0 | 0 |
| Sentence | Full | 251 | 0 | 5 |
| Sentence | Headline only | 220 | 3 | 289 |

The speed check adds the eight invented practice titles to those 324 distractors. It
compares 2,500 fresh plays of the same fixture per persona against a separate isolated
reference, including the full audit. All 7,500 comparisons matched. Timings depend on
hardware. These repetitions measure replay cost and reproducibility, not independent days.

## Build log

- 1 January 2027 IST, 04:26–04:30. Implemented the protocol and matched the three
  numerical examples from the design. All 15 unit tests passed on Python 3.11 and 3.14.
- 04:31–04:32. Ran the practice probe with the fixed thresholds. The large gap between
  the two sentence rows supports measuring specialist access separately. No changes to
  weights or thresholds followed the probe.

- 05:54. Repeated all probes with the packaged reading edition after tightening quotation and phone filtering. The table above uses this edition.
