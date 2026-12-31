# Build and evaluation plan

This is a proposed implementation sequence. The repository currently contains the assignment and planning materials only. Start with [the contract](contract.md) and [the design](design.md). Treat [the experiment file](experiment.json) as a draft to validate on practice days, then version and freeze the approved settings before starting the five rounds.

## Calendar and scope

Assume a 3 January 2027 send in India. The [email](../init/gmail.txt) gives Sunday 3 January, 11:59 pm IST. The year is inferred. Aim to have the package ready by **18:00 IST on Sunday**, leaving nearly six hours. Actual submission is separate.

| Purpose | Dates | Allowed use |
| --- | --- | --- |
| Development | 11–20 Dec 2026 | Start with the 18–20 Dec pilot. Compare larger news pools and repeated five-day sequences under the [scale proposal](research/scale.md). Discard all practice counts. |
| Training | 21–25 Dec, in order | Five distinct daily puzzles. Single autonomous run and five updates from actual play. No human intervention. |
| Optional independent comparison | 26–27 Dec | After sealing training, compare initial and fifth states with no updates or tuning. These are distinct from the official finals. Skip if time is tight. |
| Final | 28 Dec, 29 Dec, 2 Jan 2027 | First use by the final creator after freeze. One puzzle per day, same frozen state, all three submitted. |
| Submission | 3 Jan 2027 IST | Check that the day immediately before **actual send** is included. ID order follows the dates above. |

These are proposed splits. Before running, reject duplicate, future, overlapping or previously consumed final dates. Keep an access journal by date and purpose. Do not pass a multi-day news dump or an article search tool into the creator. If the send date changes, recalculate the mandatory day and allocate an untouched date before accessing finals. Never pretend a seen day was unseen. A mandatory date already used for development is a real protocol conflict to disclose.

## Minimum practical architecture

Use a single Python project with a pinned interpreter and dependency lock. Start with the standard library for search, process I/O, scoring, hashing and JSON, plus an HTML parser for ingestion, strict typed validation and pytest. A local model server is an optional dependency for **fresh clue drafting**. Choose CPU-first defaults until a practice benchmark shows otherwise. The official checker runs unchanged. Avoid a database, hosted services, an orchestration framework and a UI on the critical path.

| Proposed owner | Inputs → outputs | Boundary or invariant |
| --- | --- | --- |
| `news/` | Date → approved day pack, rights manifest, rejection counts | Only component that fetches articles. Deduplicate by canonical URL and event. |
| `creator/evidence.py`, `clues.py` | Day pack → candidate answers, clue variants, provenance and fixed labels | No future day, player results or private player index. Save exact text offsets and relation checks. |
| `creator/layout.py` | Verified candidates → legal layouts and eligible variants | Deterministic node limits and eligibility rules. Preserve diverse answer sets. |
| `creator/policy.py` | Candidate pool and prior counts → sealed puzzle, forecasts, reason for choice | The adaptive state enters here. No solver call while selecting. |
| `views.py`, `solver/` | Public mask, slots and one filtered reading bundle → ordered guesses | Fresh process and newly constructed index for each play. No answers, source links, policies or other views. |
| `referee.py` | Private solution plus committed guesses → confirmations, stop, trace | No response to speculative queries. Stops immediately at 3, 4 or 6 consecutive misses. |
| `creator/update.py` | Prior state, fixed feature labels and three verified plays → next counts, explanation | Once per round. No feedback from the comparison branch, humans or finals. |
| `run.py`, `audit.py` | Manifest and snapshots → run journal, reports, checker results, export | Separate storage for training, comparison and finals. Comparisons cannot write state. |

Use the existing `creator/` and `solver/` locations. Internal records can have more fields than the submission JSON. Keep the submission serializer small and faithful to [the sample](../init/sample_puzzle.json).

## Work in this order

### 1 · Establish the test harness first · 1 Jan morning

- Pin the environment, add cache and secret exclusions **before** fetching text, snapshot the starter file identities and write validators for all fields. Parse a board from cells independently of the constructor. Rebuild the sample and the [four-letter shared-start fixture](research/construction.md).
- Replay the sample's recorded guesses through a referee. Confirm 5/6/5 with only the sports fan giving up. Include the [checker mutations](contract.md), all hits, all misses, a reset after two misses, threshold at the last guess, duplicates, truncated traces and a blank that ends a game.
- Define a minimal player protocol. Start with `mask + [{id,row,col,direction,length,clue}] + [{title, optional body}]`. The player emits exactly `{word,guess}`. The referee responds with `{hit,stop}`. No key, round, score target, per-clue title, topic hint or guessed-letter correctness mask goes over this channel. The player only writes its own accepted guesses.

**Exit check.** The sample passes the unchanged checker. An invalid or incomplete trace cannot enter the learning log even when the supplied script accepts it. A private key mutation under scripted replies leaves player actions unchanged.

### 2 · In parallel, prove that reading and clue writing work · 1 Jan

**News and editor.** Implement [dated ingestion](research/news.md) and cache normalized practice packs. Start with 10 usable articles per core subject, including distractors. Use a fixed expansion order under the agreed request cap. Verify publication date, rights, canonical title, article completeness and topic before any clue drafting. Screen out distressing and ambiguous events. Prefer recognizable, single-token answers.

Give the drafting model numbered evidence sentences, allowed answer spans and a schema for `span_id, cue_type, clue, supporting_sentence_ids, identifying_detail`. Verify the source spelling in code and use program-derived metadata. A clue's category comes from the writing instruction and a check of its distinguishing detail. Reject mismatches. Do not infer “indirect” from an observed miss. Keep a separate flag for whether a title supports the fact. Prefer at least one body-supported detail per subject when fair. Reject unsupported claims, clues with equally plausible rivals, repeated events and cross-clue leaks.

**Player.** Implement [the fixed lexical reader](research/player-and-clues.md). Use the invented ORIN/REED case and independent pairs of answerable and unsupported practice questions. Choose evidence thresholds by exact-answer precision, recall and false-answer rate on these examples. Compare titles alone with allowed bodies on the same practice board, keeping the streak limit fixed. Record which actions change and why. Confirm an already solved cross can break a tie.

**Exit check.** Show at least one case where a specialist's extra evidence changes a decision, one where a crossing resolves a rival and one where the player honestly abstains. Test an off-topic canary, A–B–A session repeatability, identical public bytes and no hidden tokens in the actual serialized view. If paraphrases always fail, evaluate one fixed synonym map or a local span reranker using the same practice labels. Do not adjust the reader to land in the target band.

### 3 · Connect the first full day · 1 Jan afternoon

- Attempt 24 or more distinct, supported answer candidates across all three subjects as a starting target. Keep scarce-subject words and short entries. Freeze access checks on the complete day. The fallback for thin coverage is deterministic expansion on the same day.
- Implement [bounded placement](research/construction.md) with a starting budget of 50,000 expanded partial positions split across multiple starting words. Keep up to 32 distinct legal layouts, cap near-duplicate answer sets and try the finite templates if needed. Count and explain rejections. Search limits are pilot values. Runtime measures performance but must not decide a winner.
- Require eight distinct events, coverage of all core subjects, all eight answer tokens present in every reading view and one fair clue per entry. With two alternatives per slot the upper bound for the retained geometries is 32 × 256 = 8,192 combinations. Cache the distribution calculation by the counts of the four clue types per reader, streak limit and state.
- Run a complete practice day. Inspect the masked puzzle before revealing the sources. Track lead → full story → supported answers → surviving clue pairs → distinct legal grids. Test source-date failures, unwanted runs, spelling collisions and answer text embedded across punctuation.

**Exit check.** All three development dates can make a valid puzzle under the same settings. There is meaningful choice among clue styles and stories. Report each day's time, distinct choices, blank rate, useful crossings and rejection reasons. Correct a weak generator on practice dates, never by degrading the reader. If the model is slow or inaccurate, use the typed fact templates tested in step 2. Do not switch writer modes mid-experiment.

### 4 · Test the learning mechanism and freeze · 1 Jan evening to 2 Jan morning

- Implement [the four count pairs, selection recurrence and matched baseline](research/learning.md). Verify the worked selection reversal by enumerating all binary paths. Confirm absorbing terminal states, normalized probabilities, no updates on skips, a loss of one for 4 and 7, and zero for 5 and 6. Include the [flat and saturated cases](research/stress-test.md).
- Rehearse a five-step run on synthetic days with the network disabled. Interrupt after a selection and after a state write. On recovery keep the sealed choice, refuse duplicate updates and reconstruct the same state history. A timeout or malformed output is an infrastructure failure, never a miss.
- Freeze code revision, dependency lock, player and writer settings, model digest if used, seeds, budgets, tie-breakers, article filters, score, schedule and initial priors. Store digests and a named run ID. Start official training from the published priors, with fresh memory.

**Exit check.** No practice counts persist. Changing a comparison record has no effect on training. Reversing persona execution order leaves the state identical. The date guard blocks final material. An offline replay from the cached day packs and candidate pools reconstructs selections, play traces and updates without a drafting model or network. This tests decisions and learning separately from fresh clue generation.

### 5 · Execute once and evaluate · 2 Jan

The eventual CLI should support these commands. **They do not exist yet.** The training invocation handles all five dates, including automatic preparation and updates, without edits between rounds.

```text
python -m run train --manifest config/frozen.json --out runs/train
python -m run compare --sealed runs/train --out runs/comparison
python -m run replay --sealed runs/train --offline
python -m run final --manifest config/frozen.json --state runs/train/state-5.json --out runs/final
```

Only the first three belong to 2 January. Run the fourth after the last day is complete. A comparison reads sealed pools and uses initial counts. Reuse the trace if the choice is byte-identical. Otherwise play the control choice in fresh sessions with no path back to training. Day one must match. Do not use a shadow play as a second chance to select.

Save an append-only run journal. For each training day, write inputs and selection before play, then the validated traces, then atomically publish the next state and a log entry. Reconstruct the five-entry human-readable log from the journal. Keep comparison results in a separate report.

| Field group | Minimum useful content |
| --- | --- |
| Identity | Round, date, code and policy versions, day, pool, prior state and masked board digests |
| Choice | Selected ID, fixed-prior ID, forecast per persona, topic and cue counts, reason for any changed choice |
| Observations | Three totals, give-up flags, blanks, wrong answers, unvisited IDs, trace references and known letters at each attempt |
| Update | Four old pairs, hits and misses added by cell with affected IDs, new pairs and rates, resulting state digest |
| Explanation | One plain sentence grounded in actual changes. If the next day's choice is unchanged, say so. Mark the fifth as frozen for finals. |

**Report improvement honestly.** Primary measure is adaptive minus frozen mean distance to [5,6] over rounds 2–5. Negative favors the adaptive policy. Show the full table of paired days including day one, the number of in-band personas, days with all three in band, worst distance, realized mean plus half worst, and abandonment. On the same reached entries compare both pre-play forecasts by squared error. Report denominators and changes of choice. Separate any optional two-day audit. Four informative training comparisons cannot support a claim of general superiority.

### 6 · Run the held-out days and package · 3 Jan

- After midnight IST, verify the mandatory day has completed and that the archived edition is available. Load the **same** frozen fifth state for every final day. Keep player memory empty. Commit each puzzle before its three plays. Record state equality before and after each. Never reroll, hand-edit clues or replace a day because of a score.
- Run independent evidence checks on all 24 entries, verifying the URL, title, first publication date, spelling and supporting fact. Validate all nine traces. If infrastructure fails, recover using the sealed inputs and choice. If a real logic or factual defect invalidates a final, retain the failure record and disclose the issue. Do not present a rerun on seen news as unseen.
- Produce UTF-8 `final-1.json`, `final-2.json` and `final-3.json`. Run the existing checker on each and capture its exit status. The planned validation command is below.

```text
python init/check_puzzle.py runs/final/final-1.json runs/final/final-2.json runs/final/final-3.json
```

- Add exact fresh-run and offline replay instructions, pinned revision, attribution manifest, five-entry log, raw comparison table and a one-page note. Verify a clean checkout. Keep credentials, excluded article content, private caches and machine-specific paths out of Git.
- Structure the page around one real before/after choice, a compact paired-results table, all nine final scores, rejected alternatives, factual and human-play limits. Distinguish agent scores from human opinion. If a reviewer is available, ask them to solve a masked board before seeing sources and note any plausible rivals. State explicitly when no human review occurred.
- Verify the [delivery requirements](contract.md). **Sending is outside this stage.** If time gets short, drop the optional independent audit, demo UI and extra model comparisons first. Preserve the blind player, provenance, frozen run, five log entries, three files and one page.
