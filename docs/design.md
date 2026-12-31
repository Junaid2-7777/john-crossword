# Design decision · one board, three readings

**Build an editor that learns which facts make a fair clue.** When an answer appears in a headline, all three readers have a chance to recall it. A detail buried in the report may help only one of them. Use that difference to select the next day's mix of stories and clues. The same puzzle goes to everyone.

Consider [the cricket example](research/news.md). A reader who saw the headline could identify the team that dismissed South Africa for 150. Knowing which opponent led by 310 at the Wanderers requires more context. Both clues have the same seven-letter answer. No letter, article permission or player setting needs to change. This makes a change to difficulty easy to show and easy to test.

## Options considered

| Idea | Appeal | Failure mode in this brief | Decision |
| --- | --- | --- | --- |
| Ask one LLM to produce a complete puzzle, play it and rewrite its prompt | Quick demonstration | Difficult to audit key exposure, accidental grid runs and what changed. A rewrite shifts many things after three plays. | Reject |
| Pick eight titles, blank one word from each, fit them on the sample mask | Cheap and reproducible | Locks the word lengths, encourages copying, can fail even with ample news and gives specialists little advantage | Keep occasional blanks and the bare mask as independent fallbacks |
| Fit three separate readers, randomize errors or give adaptive hints | Easy to steer scores | Changing the measurement instrument makes the result meaningless. Advice during play can leak answers. | Reject |
| Reinforcement learning or a bandit over whole layouts | Directly optimizes a reward | Five selections, disappearing arms and new vocabulary each day. Even one good result is hard to attribute. | Reject for this experiment |
| Restrict two or three answers to inaccessible text | Can force a score ceiling | An extractive reader cannot recover an absent token unless every letter is confirmed. Tuning impossibility rewards a weak solver. | Reject |
| Evidence-backed clue variants, deterministic layout search, frozen reader and four learned rates | Makes the intervention inspectable, cheap to replay and comparable on the same dates | Coarse rates overlook word familiarity, cross effects and variable clue quality | **Primary design**, conditional on development tests |

The closest [news-construction paper](https://arxiv.org/abs/2308.04688) can use external fill. Here every entry needs news provenance. [Boswords](https://www.boswords.org/spring24nutsandbolts) gives a useful example of varying the clues on one puzzle. [Our synthetic check](research/stress-test.md) shows why the variants must actually change how the reader plays.

## One round

```mermaid
flowchart TD
    A[Verified dated articles] --> B[Three reading views]
    A --> C[Evidence, answers and clue alternatives]
    C --> D[Connected 9 by 9 candidates]
    D --> E[Select and seal one puzzle]
    L[Prior play counts] --> E
    E --> F[Shared mask, slots and clues]
    E --> G[Referee with the private key]
    B --> H[Fresh player per persona]
    F --> H
    H -->|Committed guess| G
    G -->|Hit or miss and stop| H
    G -->|Three completed traces| J[Update counts and write round log]
    J --> K[State for the next day]
```

**1. Fix the evidence.** Collect a day's verified articles, including distractors, using [the ingestion rules](research/news.md). Assign each story a topic on subject matter, then lock it. All three readers get the title of every accepted story. Only specialists also get the full regular text for their subject. Retain the same set in all comparisons. Exclude summaries, answer labels and clue-to-article hints.

**2. Write more good clues than we need.** Propose single words of 3–9 letters, preferring headline terms with strong supporting facts. Save the source sentence, offsets and relations. Draft a direct and a more indirect clue when both are fair. A local model can do the writing. It has no role in deciding the solution key, the official score or the numerical updates. Give it only the current article and allowed spans. A relation template can handle clear cases. Reject unsupported, ambiguous, leaked and insensitive clues before scoring difficulty. See [the worked example and rubric](research/player-and-clues.md).

Record two separate properties. **Can this reader form the answer?** Require yes in all three views, using an independent token check. **Can this reader find the distinguishing fact?** Mark whether the title alone supports the key relation. A headline may contain the answer even when the distinguishing evidence is in the body. Keep that distinction in the audit. No access to private player rankings is needed.

**3. Build the candidate set independently of the learned policy.** [Search whole-word placements](research/construction.md) with letter indexes, backtracking, a bounded number of nodes and an independent maximal-run check. Require distinct events, all three core topics, and at least one usable clue per slot. Prefer several topics near the center, useful crossings for difficult names, and a mix of subjects, common nouns, places and people. Prefer two or more entries per core subject when quality allows. Avoid crossing two obscure names with an uninferable letter.

Keep a small, diverse set of geometries and valid clue choices. The finite template fallback still uses only same-day news. If a fixed expansion schedule is needed, rebuild the reading sets before sealing the pool. The final daily pool, its hash and selection order must be identical inputs to the adaptive and frozen policies. The learned state changes **which** puzzle and variants leave this pool.

**4. Choose before asking the player.** Use [four smoothed hit rates](research/learning.md) for full vs headline access crossed with direct vs indirect clues. For every board, forecast each persona's distribution over total successes, including its miss-streak limit. Penalize misses of the target interval in either direction. Minimize the average expected distance plus half the worst reader's expected distance. This discourages sacrificing one persona for the others. A prediction is an approximation. Save the expected totals, loss, alternative with the initial rates and actual choice before the first guess.

Resolve ties by a fixed editorial order, then stable ID. A practical order is more distinct core topics with two entries, fewer single-crossing indirect answers, more cross-topic intersections, fewer repeated clue openings and then the ID. Disqualifying flaws are hard gates regardless of forecast. Never choose between puzzles by playing them first.

**5. Play without seeing the solution.** A deterministic retrieval agent builds an index from one permitted reading view in a fresh session. It uses the clue, length and letters from its own previously confirmed answers. It can defer uncertain words and revisit them after a crossing. It submits each word at most once. A referee scores exact guesses and stops on the relevant streak or exhaustion. A low-confidence blank counts as a miss. Everyone receives the same masked board. Scores of zero and eight are both possible. No target, previous plays, creator code path or hidden solution goes into the player.

**6. Learn after all three finish.** Count observed hits and misses by clue type and access. Add them once to the state. Unvisited clues are missing observations. Persist the updated rates, deltas, relevant word IDs and an explanation generated from actual records. The only learned state is four pairs of counts. A model draft, critique, baseline, human reaction or final score cannot change them. The fifth update creates the final frozen state.

## What would make this convincing?

Show one real sequence spanning two rounds. Identify a category that missed, show the counts changing, then show what a frozen creator would have picked on the next day's same pool. When the choice changes, display both decisions and both independently recorded scores. If only the predicted probabilities change, say that selection stayed the same. Avoid inventing a causal explanation for a multi-clue change.

Two complementary checks address different questions.

1. **Matched decisions.** Compare the adaptive choice against the frozen initial state on rounds 2–5 after sealing the learning run. Day one is a required equality check. Show all comparisons, including ties, declines, raw scores per reader, the mean distance and the worst-reader penalty.
2. **Matched predictions.** Before playing, log both policies' forecasts for the actual selected clues. Score them against those same attempts. Lower prediction error alone does not establish better puzzles. A reader who quit supplies no labels for the remaining clues.

Finally, publish the three untouched days from the same frozen creator, plus an evidence and playability review. The answer to “did it learn?” comes from traceable policy changes. The answer to “did it improve?” comes from performance against a control. Whether a person enjoyed it needs separate evidence.
