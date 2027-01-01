# Verifying a saved run against its sources

[The proof module](../../engine/proof.py) checks whether the saved decisions,
clues and reader inputs can be reproduced from the supplied editions. Start at
the [repository README](../../README.md) for the project and the
[formal runner](formal.md) for report and event fields.

## Try the tests offline

Run `python -B -m unittest tests.test_proof` from the repository root. The
[tests](../../tests/test_proof.py) use invented stories, a mock library, real
isolated reader processes and the original [checker](../../init/check_puzzle.py).
The mock checks the request to rebuild the clue bank. A real bank rebuild requires
the saved syntax inputs.

For a short example using only the test data, run this Python code from the same
directory.

```python
from engine import formal
from engine.proof import verify_sources, wire_check
from tests.test_formal import _held_out
from tests.test_proof import _library
from tests.test_suite import _first_block

practice, unseen = _first_block(), _held_out()
library = _library([*practice, *unseen])
training = formal.train(practice, isolated=False)
results = formal.finals(training, unseen, send_date="2026-12-21", isolated=False)

print(wire_check(results["rounds"][0]["puzzle"]))
proof = verify_sources(results, library, training=training)
assert proof["puzzles"] == 3 and proof["plays"] == 9
```

## Check a released pair of reports

Use a fresh [Library](../../engine/library.py) pointing to the supplied `data`
directory. Its layout limit, layout seed and search budget must reproduce the
[edition manifests](edition.md). The library caches inputs for its lifetime.
Construct a new instance after changing files. Keep trusted copies of the original
report digests and compare them before checking a downloaded report.

With the decoded training and final reports in `training` and `results`, use
the following calls for a full check of both phases.

```python
from engine.library import Library
from engine.proof import verify_sources

library = Library()
checks = dict(recompile=True, replay=True, check_wire=True)
train_proof = verify_sources(training, library, **checks)
final_proof = verify_sources(results, library, training=training, **checks)
```

1. `formal.verify` checks the report digest, boards, committed attempts, count
   changes and metrics. It regenerates each update explanation from the observed
   counts and rate changes, so a false explanation fails even after the report
   digest is recalculated. A final report also requires the original verified training
   report. Its digest, dates, fifth checkpoint, seed and sample size must agree.
   The final dates must exclude training and include the calendar day before the
   declared send date. A final verification checks the three final boards. The
   training call covers all five training boards and their five controls.
2. For every day, reopen the recorded reading budget and compare the complete
   manifest. Reselect with the saved state, seed and sample size. Compare the full
   choice, including grid, ordered word IDs, answers, article IDs, exact clue
   variants, cue labels and forecasts. Compare each submitted source title, URL
   and publication date with its actual article.
3. Recreate each [reader's view](player.md) from all included stories, including
   distractors. Check the private view hash and shared masked board hash. Every
   recorded evidence excerpt must appear in the permitted reading.
4. The three optional flags default to false. `recompile=True` first asks the
   library to rebuild the banks from cached syntax. `replay=True` launches fresh
   isolated readers and compares every puzzle, ordered guess, audit and metric.
   `check_wire=True` runs the supplied checker separately on each board.

The return value includes `kind`, `report_digest`, `days`, `puzzles`, `plays`,
`attempts`, the three flags, `replayed_plays`, `wire_checks`, `receipts` and a
content `digest`. Receipts follow date order, with each training board immediately
followed by its control. Each records the puzzle ID, date, choice ID, manifest and
puzzle digests, shared board hash, three view hashes, play and attempt counts and
the optional `wire` receipt. Mismatches raise an exception. Checking the training
and final reports together covers 13 puzzles and 39 plays. Including the separate
two-day audit brings the total to 17 puzzles and 51 plays.

## What the starter checker establishes

`wire_check(puzzle)` writes just the submitted puzzle as canonical UTF-8 JSON
inside a temporary directory. It checks the original script's SHA-256 with
line endings normalized to LF and launches the script in a fresh interpreter.
Both a zero exit status and the exact `PASS puzzle.json` line are required. The
receipt contains `puzzle_id`, `puzzle_digest`, `checker_digest` and `status`.
It contains no machine paths or timestamps. An unusual ID outside the simple
letter, digit, underscore and hyphen grammar gets the receipt label `puzzle`.
The actual file and its digest retain the original ID.

The [contract](../contract.md) separates structure from provenance. Changing a
source URL to another well-formed address can still pass the checker. An edited
reader explanation can still cite a genuine excerpt. Source verification catches
the former and fresh replay catches the latter. These checks establish agreement
with the supplied files. Factual fairness and enjoyment still need human review.

## Decision log · 1 January 2027 IST

- 06:00. Matched the local starter checker to its committed original before pinning
  the version. Kept its output independent of the temporary folder name.
- 06:03. All 13 tests passed on Python 3.11 and 3.14. The changed-URL case passed
  the original checker and failed the source comparison as intended. No live news
  or official training material was opened.
