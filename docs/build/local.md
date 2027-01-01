# Running locally

Start with `python run.py` in the repository root using Python 3.11 or later. Keep the terminal open. It prints the address before requesting a browser tab. The HTTP listener binds to `127.0.0.1`. The first choice of port is 8787. If the port is taken, the launcher asks the operating system for an available one.

The app reads its [static interface](../../web/dashboard.zip), news, clues and reference studies from the checkout. It verifies the interface and the scripts linked from the home page before launching. A browser helper that blocks for the life of the window cannot block HTTP requests. If automatic opening is unavailable, copy the printed address into a browser on the same computer. For a terminal-only start use `python run.py --no-browser`. To choose a port yourself use `python run.py --port 9010`.

## Where work is saved

Use a writable checkout. The server opens a private SQLite journal in `.local/`. Only one process at a time owns a home directory. Another `python run.py` opens the existing server. Console experiments can also join it if the engine and available editions match. Use `python run.py --home path/to/a/folder` to test with a separate journal in a writable directory.

Experiments and verification append measurements to [benchmarks.json](../../benchmarks.json) at the root of the checkout. All homes in that checkout share this one history. Git will show local changes after you run an experiment. See [the benchmark guide](benchmarks.md) before moving or restoring a checkout with new results.

**Play** saves personal entries in the browser at the current local address. A different port or browser profile will have its own entries. Experiment results and live progress belong to the Python journal. Closing a tab leaves the engine running. Stop the engine with **Ctrl+C** in its terminal. The worker stops at a safe point. You can reopen the same home and choose **Runs → Unfinished → Resume**.

## Recovering work

- **Unexpected exit.** Reopen the same checkout and home. The operating system releases the ownership lock at process exit. The engine marks unfinished jobs as interrupted. Resuming checks the original engine, inputs and any saved selections, then continues from committed results. Do not copy or edit a live SQLite file.
- **Low disk space or read-only storage.** The worker reports the problem to the browser and terminal even when saving its final status fails. Keep the journal and any adjacent `-wal` and `-shm` files. Stop the process, check space and permissions, then restart on the same home. For suspected damage, preserve a copy of the entire closed home before trying a fresh `--home`. An unreadable database may require restoring a backup.
- **Earlier revision.** Results made by another engine or edition remain listed under Runs. Completed rows can be exported. To resume or replay them, use the matching checkout. Cached included runs from other revisions stay out of the puzzle picker.
- **Incomplete copy.** Restore `web/dashboard.zip` if the interface is damaged. Each included experiment imports independently. If a study cannot be loaded, the dashboard identifies the corresponding archive. If the publication index itself is unreadable, the launcher falls back to the ten practice dates. Restore affected files from the same revision. The command `python run.py verify` still requires the full set of release evidence.

The interface uses no remote scripts, analytics, external fonts or hosted service. Following a credited publisher or repository link deliberately opens that external site. A person with access to the same machine and repository can inspect the stored answer keys. The [masked game](play.md) is designed for ordinary play on a trusted local computer.
