# Benchmark history

[benchmarks.json](../../benchmarks.json) is the cumulative experiment record. Every entry has an increasing sequence number, a stable key, a UTC recording time, the previous event’s SHA-256 and its own SHA-256. The recording time is the time of import for historical results. Use the original creation time and source revision where available to place an experiment in development history.

## Read or check the file

In the dashboard open **Runs → Benchmark log**. The first totals count journal results across revisions. The tabs split runs, standalone studies, evidence and checks. Search by name, date, budget or run ID. Open a run to jump to any row and expand its plays, attempts, stops and layout. **JSON** downloads a consistent snapshot while append operations continue. Individual results also have a smaller download.

Open **Saved checkpoints** on any multi-entry result. Move the slider or use the arrow keys to find the original measurement, including entries written between other jobs. **Latest checkpoint** returns to the live end. The horizontal axis follows save order. An equal distance between saves can cover different amounts of work and time. Each step holds the last recorded count until another measurement arrives. A run’s untried count is eight slots per actual play minus attempts. A single puzzle’s interim record never replaces a cumulative count. **Save entry** downloads the full JSON at the selected sequence number.

Under **Scores by puzzle**, expand a row to replay either creator’s choice. Links appear when this checkout contains the original execution or its published copy. The server checks the run ID, creation time, input identity, settings, scores and complete record fingerprints for the batches covering the visible rows. An older revision or a different local journal can still show scores even if the corresponding puzzles are unavailable. Large integer fields in the saved entries arrive as exact decimal text for display. Downloads preserve their original integer values.

```sh
python -B -m tools.benchmarks check
python -B -m tools.benchmarks check --archives
python -B -m tools.benchmarks check --archives --git-history
python -B -m tools.benchmarks check --journal .local/history.sqlite3
python -B -m tools.benchmarks sync --journal path/to/history.sqlite3
```

The first command streams the file and checks the chain, row order, scores, paired controls and counts. Add **`--archives`** to [compare the published files](../../tools/benchmark_coverage.py) with the log, even on another computer without the original databases. For each included execution it checks the settings, creation time, totals, summary, every score row and the original record fingerprints. For formal results it also checks the proof receipt. It requires each study JSON on disk to match an original measurement or a recorded historical report. For the two additional dates and 32 rate settings it compares the individual outcomes with the saved checkpoints. The design, date decision and PDF receipt are checked separately by [release verification](release.md).

In a full local Git clone, **`--git-history`** also [checks the earlier versions](../../tools/benchmark_versions.py). It follows the first parent of every commit from the beginning to the current revision. From the first appearance of the log onward, any deletion or reduction fails the check, even if a later commit restored the original file. Each different version must equal the current file through a complete event, with the JSON array and object closed at that point. The comparison streams exact bytes and never switches branches or changes files in the index. A running job may append more events while the comparison is in progress.

The result lists how many commits and distinct versions were checked, the first and latest ledger commits, the number of committed events and the count added locally through the snapshot. This verifies the history present in that checkout. It cannot recover an observation a program never saved or detect a rewrite of every copy of the repository. Source ZIPs and shallow clones can use the first two commands without Git history.

Use `--journal` on a **stopped** experiment for an exact comparison against its private database. Repeat the flag for additional journals. The final command imports missing results from an older journal in read-only mode. It never starts or cancels an experiment.

Use `sync` with trusted John Crossword journals. Completed summaries are retained, including frequently chosen answers and article identifiers. A modified database could include extra fields. Before extending an execution, the importer verifies every earlier batch at its original boundary. A conflicting prefix or completed summary stops the import. During a run the writer remembers which rows it has verified and checks again on restart.

For example, this prints all completed journal runs without allocating one giant JSON object.

```python
from engine.ledger import Ledger


def show(event):
    data = event["data"]
    if event["event"] == "state" and data["status"] == "completed":
        print(data["run"], data["through"], data["plays"], data["attempts"])


Ledger().check(show)
```

## What counts once

| Event | Meaning |
| --- | --- |
| `run` | One local execution. Its ID combines the journal key, creation time and input identity. It records the original configuration. |
| `rounds` | Consecutive positions, cumulative counters and a digest of the original complete records. Count these rows for puzzle results. |
| `state` | A status change such as pause, interruption or completion. The last completed state contains the saved summary. |
| `stage` | A committed formal decision or play before pairing. The later row includes its result. |
| `study` | A standalone evaluation, such as changing a single clue or a news budget. Its own design determines the denominator. |
| `evidence` | A report, diagnostic or measurement. It can describe results already recorded in another event. |
| `verification` | A replay, check or test report. This contributes no new experimental trials. |

Standalone commands also record starts, failures and available progress. The lack of a terminal event is evidence of an unfinished invocation. All ordinary local runs, including those created through the browser, custom home directories and the release command, use the same log in the checkout. Browser test runs have their own origin. Unit-test fixtures use temporary files. Imported reference copies are read-only views of existing executions and contribute no additional plays.

If a calculation finishes but the report export or comparison fails, the failure event retains the measured results and the error type. Commands in check mode are verification throughout. They can repeat the work of a study without adding another experiment to the count.

The file names every column in `round_columns` and orders the readers in `readers`. Positions start at one. Scores are words solved out of eight. The learning and fixed arrays use sports, entertainment and current affairs order. A null fixed score means there was no comparator. Shared outcomes in a practice pair cost three actual plays. Distinct choices cost six. Formal training executes the control independently. Missing fields in older journals remain null. A choice prefix is a display aid. The full source-record digest contributes to the batch fingerprint.

## Historical coverage

- Imported saved journals including development, interruption tests, browser checks and the full scheduled runs. A copied journal has the same execution ID. Two runs using the same settings still have separate IDs.
- Recovered every version of the 12 original tracked JSON reports through `d1ccd57`, including superseded reading, wording and early-edition reports. Imported measured observations from the accompanying development notes. Each tracked source has its commit, path, file digest and line range where applicable. With the full Git history, `python -B -m tools.benchmarks published` verifies and imports these original sources idempotently.
- Preserved local practice rehearsals, timing records and earlier checks as separate entries. Some early probes saved only aggregate counts. Do not infer missing scores or treat later replays as the original observations.
- For 13 early probes, the `supplements` field links later evidence to its original key. This includes the topic split for the 256-word probe, missing layout and score counts, and labels for early tables. Each supplement adds zero trials and zero plays. The two [interrupted drafting studies](news.md#alternatives-tried) include only the saved observations.
- Recovered the original eight-date reading pilot (64 boards, 576 plays), the three-date wording pilot (39 matched pairs, 234 plays) and earlier solver and layout probes from contemporaneous command output. These were separate from later ten-date studies. The original eight-date report had no complete printed fingerprint. Unlabeled values retain their printed order.
- Results are numerical records, configurations and provenance. Original source articles and full puzzle traces remain in their respective datasets or journals. Personal guesses, raw exception text and machine paths are excluded.

## Durability

SQLite commits a result first. The engine appends the first five rows immediately, then publishes at least every 50 completed rows or on the first result after two seconds, whichever comes first. State changes, completion, shutdown and restart also flush progress. During a long search there may be no new result.

Writers coordinate with an operating-system lock. An exact retry adds nothing. A changed payload under an existing key raises an error. Only the closing JSON punctuation moves when extending the array. Existing event bytes are preserved. The pending append is synced to disk first and removed after the enlarged file and local tip are synced. On restart a matching interrupted append can be completed. A different tail, missing prior file or invalid checksum stops the append. Keep the journal and any hidden recovery files when investigating a storage failure.

If the log is temporarily unwritable, the job retains its SQLite results and retries at the next checkpoint. A damaged ledger must be restored from an intact copy before syncing. The digest chain detects inconsistency. Git checkpoints and local tip records provide independent history for detecting truncation. They do not prove when a measurement happened or prevent a person with access from editing all copies.

New results change this working copy locally. The engine performs no upload, Git commit or network request to save them.

## Individual rate decisions

The [32-setting comparison](rate_plan.md) stores its score records in `study-progress` events with `tool` equal to `rate_study` and `mode` equal to `write`. This command can pick up an interrupted schedule from the existing measurements. A token binds its input archive and code. It records the first completed trial, then batches through each multiple of ten. Processing a saved prefix again adds no second copy of its rows.

Each row is an array of four values.

| Index | Meaning |
| --- | --- |
| 0 | One-based position in the full-reading archive. Positions 1, 6, 11 and so on start new trials and have no earlier feedback. |
| 1 | SHA-256 of the original record fingerprint and 32 selected puzzle IDs in order. |
| 2 | An array of 32 zero-based indexes, one for each setting. Identical choices within a decision share an index. |
| 3 | Outcomes in first-choice order. Each array holds the three scores, total attempts, the number who reached their stop threshold and the number who stopped before the last slot. |

For a row `r`, read `r[3][r[2][mask]]`. The five bits in the mask indicate which rates use earlier observations. The bit values are 1 for direct clues with full text, 2 for indirect with full text, 4 for strong headline hints, 8 for low and 16 for partial. A mask of zero gives the control. A mask of 31 gives the learner. The separate compressed score table contains these same rows in archive order, one JSON array per line. The verification command recomputes the totals. Adding `--replay` reruns selection and play from scratch.

## Two additional dates

The [transfer comparison](transfer_plan.md) writes one `study-progress` entry per completed date and search offset. For `tool` equal to `transfer_study` and `mode` equal to `write`, the `row` field lists the four chosen IDs and scores by board ID. The cumulative counts include shared plays once per decision. The recovery token binds the pre-play schedule and study implementation. An interrupted comparison can only resume from a consecutive prefix with matching days, offsets, IDs and counters. The final verification runs the same comparison from scratch without claiming any new trials.

## Following the learner for ten days

The [ten-day comparison](scale.md#what-if-the-creator-keeps-learning--1207-ist) records every completed search offset as one `study-progress` event for `ten_day_study` in write mode. The offset is `done - 1`. Each event has ten daily `scores` objects in date order. Days one through five share policy A. On days six through ten A continues, B freezes after five, C restarts and D uses the initial rates.

Each letter maps to an array containing the puzzle fingerprint, the sports, entertainment and current affairs scores, the number of guesses, the number who reached their limit and the number who stopped early. Identical fingerprints within a date and offset represent one set of three plays. `python -B -m tools.benchmarks check` rechecks the possible stop counts, shared scores, cumulative plays and attempts, trial fingerprints and the score table digest. Independent replay with `python -B -m tools.ten_day_study --check` records verification fingerprints without duplicating the scores.

## Clue-order analysis

The [order comparison](order_plan.md) works from existing plays. For `tool` equal to `order_study` and `mode` equal to `write`, each `study-progress` event contains one or more complete trials. The cumulative `replayed_plays` and `replayed_attempts` count the practice records checked. They add nothing to the original sample. In each row, the trial number and fingerprint of its five original records are followed by four pairs of board references for days two through five, then any newly observed boards.

References count from zero in order of first use across the entire table. Each pair gives learning first, then fixed. Each new board carries the date, choice ID, fingerprint of its grid, clues, plays and reader audits, three attempt counts, three stop flags and the three sets of order counts. Reader order is sports, entertainment, current affairs. Each reader record contains the actual score, the number immediately answerable, then three histograms indexed from zero to eight. These count orders by score, stopped orders by score, and all orders by attempts. Every full histogram counts 40,320 orders.

The log supplies the recovery prefix for `python -B -m tools.order_study --write`. Each recorded trial is checked against its five original positions before use. After publication, `--check` recounts the distributions and `--check --replay` also reconstructs every play and recalculates the order counts. The public archive check compares the entire uncompressed table with the original measurements.

## Learning curves with the same test date

The [schedule comparison](sequence_plan.md) records a `sequence_study` checkpoint for each batch of up to 500 positions. Rows contain the update count, zero-based starting position across all layers, puzzle indexes, newly encountered puzzle records and a fingerprint of the ordered dates, prior counts, puzzle indexes and new results. Puzzle indexes count from zero in order of first use. Within an update count of *k*, the order of positions is `itertools.permutations(range(10), k + 1)`. Zero stands for 11 December. The last entry in a position is always the test date.

Each new puzzle carries a choice fingerprint, a second fingerprint covering the played board and reader audits, the date, scores, attempt counts and signed observations in play order. The absolute value of an observation identifies one of the five clue groups in the report’s `cells` list, starting at one. Positive means a hit. Negative means a miss, including a blank. A skipped slot supplies no value. The table shares identical plays of a dated puzzle. The cumulative counts include only the actual executions. The proof of the full schedule recounts each test position as many times as there are legal continuations.

## Final clue ratings

A [masked review](playability_plan.md) records a flag for every item and reviewer in packet order. The recorded digests bind the exact packet and both sets of notes. The review adds no reader plays to the experimental totals.
