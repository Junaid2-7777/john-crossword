# Working on John Crossword

Run [`python run.py`](../run.py) from the repository root with Python 3.11 or newer. The launcher serves [the bundled dashboard](../web/dashboard.zip) directly. You only need Node.js when editing or testing the dashboard.

## Find the code

| Task | Start here |
| --- | --- |
| Follow a command or launch the dashboard | [Command parsing and dispatch](../engine/cli.py), [journal ownership and startup](../engine/local.py) |
| Trace a browser request | [HTTP handling](../engine/http_server.py), [dashboard routes](../engine/server.py), [browser client](../web/lib/local.ts) |
| Inspect a reading list | [Article import](../news/), [edition library](../engine/library.py), [news search](../engine/archive_search.py) |
| Follow a puzzle from clues to scores | [Clue bank](../creator/bank.py), [grid search](../creator/layout.py), [selection](../creator/policy.py), [reader](../solver/reader.py), [referee](../solver/referee.py) |
| Trace a saved run | [Worker](../engine/jobs.py), [SQLite history](../engine/history.py), [benchmark recording](../engine/recording.py), [append-only log](../engine/ledger.py) |
| Check a report | [Study tools](../tools/), [report file checks](../tools/report_files.py), [release verification](../engine/verification.py) |
| Change the dashboard | [Components](../web/components/), [styles](../web/app/), [shared types and utilities](../web/lib/) |
| Add a regression test | [Python tests](../tests/), [shared offline fixtures](../tests/fixtures/), [browser tests](../web/tests/) |

## Check a change

From the root, run the relevant tests first, then the complete suite. For example, a news search change touches both the search logic and HTTP responses.

```sh
python -B -m unittest tests.test_archive_search tests.test_server
python -B -m unittest discover -s tests
ruff check
ruff format --check
```

Ruff is a development tool. The optional [printing packages](../tools/report.txt) enable PDF rendering tests. Some history checks need a full Git clone.

For dashboard changes, run these commands in [`web/`](../web/). Install dependencies on a fresh checkout or after the lockfile changes.

```sh
npm ci
npm run check
npm run build
npm test
```

Build before testing. Playwright starts the Python server, which reads the ZIP produced by [the packager](../web/package_ui.py). For a first browser run, install Chromium with `npx playwright install chromium` or set `JOHN_BROWSER` to a local Chromium executable. Restart an open dashboard after rebuilding to load the new archive.

**Use a separate working copy to keep the benchmark history unchanged.** Browser tests, verification and experiments can append to [`benchmarks.json`](../benchmarks.json). The `--home` option isolates the SQLite journal only. See [local storage and recovery](build/local.md).

## Preserve the published results

The [registration](experiment.json) records the exact source files used for the evaluation. Even formatting changes to the [engine files](../engine/library.py) or [registered procedure](../tools/protocol.py) can invalidate the saved results. Keep the [starter files](../init/), [saved inputs and results](../data/) and [submission](../submission/) together with their matching revision.

| Check from the repository root | What it checks |
| --- | --- |
| `python -B -m tools.protocol check` | Registered code, settings and prior benchmark identities |
| `python -B -m tools.benchmarks check --archives` | Saved archives and study reports against the [benchmark history](build/benchmarks.md) |
| `python run.py verify` | All 17 boards, 51 reader sessions, release receipts and the one-page report |
| `python run.py reproduce` | Fresh training and final reports, with the three puzzle files and improvement log exported under `runs/` |
