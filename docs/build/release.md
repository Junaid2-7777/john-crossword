# How a run becomes a submitted file

**The [date decision](date_decision.json) fixes 2 January 2027 IST as the submission date.** The three news dates are 28 December, 29 December and 1 January. Only a 2 January send makes that final edition the previous day’s news. The later organizer deadline still applies.

| 2 January index time in India | Stories indexed | Retained | Candidate answers | Source articles behind those answers |
| --- | ---: | ---: | ---: | ---: |
| 04:30:09 | 67 | 39 | 10 | 7 |
| 04:50:12 | 71 | 41 | 10 | 7 |

The [registered constructor](geometry.md) requires eight entries from eight different stories. Both early inventories fell short by one source article. Neither inventory produced a board or a player score. The first outcome was [published before the second check](https://github.com/Junaid2-7777/john-crossword/commit/7dfbb72f9738d33a11c660a7059d2eb147fdcbea). The engine began collecting the closed 1 January edition after the two failures. Some 1 January headlines had appeared in earlier discovery research. The engine used none of them in training or tuning.

## How to run the saved release

For a saved release use `python run.py`, `python run.py verify` or `python run.py reproduce`. Those commands run offline. The steps below record the original collection order. Only a fresh, uncollected run would need the publisher or the [English analysis environment](news.md).

## Freeze before collection

The [registration](../../tools/protocol.py) binds the exact player, grid search, article rules, code, common starting counts, five-day block, two follow-up dates, three unseen dates, conditional send date and prior development results. We hash file contents with consistent line endings. Public version history supplies an independent point of comparison if code or records are edited together. A matching digest alone cannot establish when someone first saw a story.

Before collection, finish the final [practice schedule](scale.md) with `python -B -m tools.release benchmark --publish`. This option writes local indexes. No hosting or data transfer takes place. Run `python -B -m tools.protocol seal`, record the printed digest and commit [experiment.json](../experiment.json) before any reserved date is opened. The original plan stays separate in the research directory. Attempting an initial seal after a reserved index, input, inventory or date decision is on disk fails. Subsequent calls check the existing seal.

## Collection order

The first column uses the pinned parser environment. Only the first column acquires news. The second uses standard Python 3.11 or later. Wait for each command to complete successfully before starting the next. The acquisition process follows the publisher’s license and robots rules, paces requests and uses one connection.

| Prepare inputs | Run and prove | Purpose |
| --- | --- | --- |
| `python -B -m tools.prepare training` | `python -B -m tools.release training` | Learn once on 21–25 December 2026 with a matched fixed creator. Save the state after the fifth update and generate the five-entry log. |
| `python -B -m tools.prepare audit` | `python -B -m tools.release audit` | Compare the two frozen states on 26 and 27 December. Neither state changes. |
| `python -B -m tools.prepare first` | Wait for the third date | Prepare 28 and 29 December. No solution selection or play. |
| `python -B -m tools.prepare window` | `python -B -m tools.release finals` once all three dates are locked | Commit all three puzzle choices before any reader gets a final board. Use the same frozen state throughout. |

On a closed date a report must have matching same-day publication and revision evidence. An indexed page that returns HTTP 404 or 410 on the complete sweep and again after all other pages is recorded with its URL, index position and both responses. Any other missing page prevents a closed edition from being sealed. Timeout, invalid response, denial of access and interrupted downloads cannot earn this exception. Late changes, duplicates and unsuitable texts have separate exclusion counts.

The index of a closed date must be retrieved on a later calendar date in India. A closed edition cannot carry a live cutoff. The backup additionally requires a retrieval time after the second failed inventory. A completed archive sweep is bound to its index and edition before parsing. After an interruption the same preparation command checks cached pages against that receipt, retaining both absence checks and fetching only outstanding material. Preserve the entire private archive cache, including `closed.json`.

## Which date counts as yesterday?

The primary plan assumes a **3 January 2027** submission. The live edition is therefore 2 January in India. This is a partial day at capture. It cannot describe stories published later. Each live check owns an independent index and article cache. Only page versions published and updated by that index’s actual retrieval time qualify. Missing article pages remain missing even after two absence responses.

1. Take the first inventory from 04:30 IST. If there is a complete edition with a valid layout, lock it. The check builds candidates without selecting a puzzle or playing.
2. If the first check reports no usable index, incomplete collection or no eligible layout, rerun the same command from 04:50 IST. Keep the first result unchanged. Stop at the first eligible collection.
3. Only if both fail those source or construction requirements, lock the backup on 1 January and assume a **2 January** submission. Discovery research exposed some 1 January headlines before this contingency was proposed. No early snapshot or clue set from that date entered the engine. Record any use of this contingency explicitly.

A missing dated index includes a 404, a 410 or an index with no original stories. Access denials stop collection. The first command can exit successfully after recording the need for a later check. Wait for successful completion with the line beginning `Final puzzle dates for` before starting finals. A date decision by itself can precede acquisition of the backup edition. The dashboard shows the assumed submission date and the latest news date alongside the download.

The outcome determines the send date. Sending on a different date would require a new preceding-day edition. No command sends an email. This procedure never considers player scores when fixing a date.

## Recovery and verification

- The registration, preparation and release commands share one OS lock. Practice scores belong to the separate local dashboard journal. Long release jobs resume from `.work/registration`. Private caches and journals stay out of Git.
- After an interruption, rerun the same command. The worker compares settings, inputs and saved decisions. It reuses existing pages, committed rounds and completed inventory records. An unfinished attempt can resume its original index. Never refresh it to obtain a different selection. If records differ, diagnose the mismatch before continuing.
- The [proof](proof.md) rebuilds each bank from the included articles and syntax, reconstructs both creators’ choices and replays each persona in its own process. The unchanged assignment checker inspects the exact puzzle and its plays. Save the proof receipt after the outputs so an interrupted export cannot silently unlock the next stage.
- Training contributes ten checked boards, the follow-up four and finals three. The full replay therefore covers 17 boards and 51 reader sessions. The first two stages include control boards even when both creators choose identically. Only the three final JSONs belong in the assignment files.
- For a saved release, `python -B -m tools.protocol check` checks the code and registration against all three published benchmark identities. `python run.py verify` additionally checks the published evidence against collection times, date decision, saved plays, generated files and proof receipts. Reproduction uses the original editions. A new crawl could see different news.
