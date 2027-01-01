"""One local owner per journal, including when a second launcher connects."""

from __future__ import annotations

import contextlib
import http.client
import json
import os
import secrets
import sys
import threading
import webbrowser
from pathlib import Path

from news.acquire import canonical, save

from . import jobs, server
from .history import History
from .library import DEVELOPMENT, ROOT, Library, code_manifest
from .recording import RecordingHistory

DEFAULT_HOME = ROOT / ".local"


def open_history(home: Path, origin="dashboard"):
    if home.parent.resolve() == (ROOT / "web" / "test-results").resolve():
        origin = "browser-smoke"
    return RecordingHistory(home / "history.sqlite3", origin=origin)


class InUse(RuntimeError):
    """A process already owns the journal."""


@contextlib.contextmanager
def owner(home: Path):
    """An OS-released lock survives neither a crash nor a power interruption."""
    home.mkdir(parents=True, exist_ok=True)
    with (home / "worker.lock").open("a+b") as handle:
        if not handle.tell():
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise InUse("The local worker is in use. Wait for the current command to finish.") from exc
        address = home / "instance.json"
        address.unlink(missing_ok=True)
        try:
            yield address
        finally:
            address.unlink(missing_ok=True)


class Client:
    """Join the dashboard for console commands without opening a second writer."""

    def __init__(self, home: Path, library: Library | None = None):
        try:
            record = json.loads((home / "instance.json").read_bytes())
            self.port = int(record["port"])
            if not 1 <= self.port <= 65535:
                raise ValueError
            self.url = f"http://127.0.0.1:{self.port}/"
            self._token = ""
            info = self.request("/api/info")
            if info.get("app") != server.APP_ID or info.get("instance") != record["instance"]:
                raise ValueError
        except (
            LookupError,
            TypeError,
            ValueError,
            OSError,
            http.client.HTTPException,
            AttributeError,
        ) as exc:
            raise InUse("The local worker is busy or still starting. Please try again shortly.") from exc
        engine = library.code if library else code_manifest()
        if info.get("engine") != engine["digest"] or (
            library and info.get("library") != library.identity(library.days)
        ):
            raise InUse(
                "The open dashboard uses a different engine or news library. "
                "Stop it with Ctrl+C in its terminal before using this checkout."
            )

    def request(self, path, body=None):
        if body is not None and not self._token:
            self._token = self.request("/api/bootstrap")["token"]
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        try:
            if body is None:
                conn.request("GET", path)
            else:
                conn.request(
                    "POST",
                    path,
                    body=canonical(body),
                    headers={"Content-Type": "application/json", "X-John-Session": self._token},
                )
            response = conn.getresponse()
            result = json.loads(response.read())
            if response.status >= 400:
                raise ValueError(result["error"])
            return result
        finally:
            conn.close()


def launch(url: str, browser: bool, *, serving=False):
    print(f"John Crossword   {url}", flush=True)

    def open_tab():
        try:
            if webbrowser.open(url, new=2):
                return
        except (webbrowser.Error, OSError):
            pass
        print("Open the local address above in a browser.", flush=True)

    if not browser:
        return
    if serving:
        # Some browser helpers wait for a visible or even closed window before
        # returning. The HTTP loop must be free to serve the very first page.
        threading.Thread(target=open_tab, name="open-dashboard", daemon=True).start()
    else:
        # A second launcher exits as soon as this call returns.
        open_tab()


def open_library():
    """Recover only practice dates if the list of published runs is unreadable."""
    try:
        library = Library()
        refs = jobs.references(library)
        return library, refs, []
    except (LookupError, AttributeError, TypeError, ValueError, OSError):
        warning = "Restore data/results/index.json from this revision to open the included studies."
        return Library(allowed_days=DEVELOPMENT), {}, [warning]


def install(app: server.App, refs: dict):
    """Treat each included study separately. Verification and release remain strict."""
    app.included = set()
    for key, ref in refs.items():
        try:
            if app.library.identity(ref["days"]) != ref["identity"]:
                raise ValueError("The recorded engine or editions differ")
            if app.store.asset(key) != ref["digest"]:
                print(f"Opening {key} ...", flush=True)
                data = jobs._load_reference(app.library, key, ref, installing=True)
                app.store.install(data)
            app.included.add(key)
        except (LookupError, AttributeError, TypeError, ValueError, OSError) as exc:
            print(f"Skipped {key}. {exc}", file=sys.stderr)
            app.warnings.append(
                f"Restore data/results/{key}.json.gz and its matching inputs to open this study."
            )


def first_puzzle(library: Library, store: History, *, runs=None):
    """Use a real, fresh practice game in a checkout without published results."""
    if runs is None:
        runs = server.current_runs(library, store)
    if any(run["done"] and not run.get("unavailable") for run in runs):
        return
    day = next((d for d in reversed(DEVELOPMENT) if d in library.days), None)
    if not day:
        raise ValueError(
            "No complete practice editions. Restore the data directory from the repository."
        )
    cfg = jobs.configure({"kind": "practice", "day": day}, library)
    key = "run-" + secrets.token_hex(8)
    store.create(key, cfg, library.identity(cfg["days"]), 1)
    result = jobs.Session(library, store, key).execute()
    if result["status"] != "completed":
        raise ValueError(result["error"] or "The first puzzle did not finish")


def serve(home: Path, *, port=None, browser=True):
    if not server.ASSETS.is_file():
        raise ValueError(
            "Missing web/dashboard.zip. Restore the bundled dashboard or rebuild it in web/."
        )
    try:
        with owner(home) as address:
            library, refs, warnings = open_library()
            store = open_history(home)
            app = server.App(library, store, assets=server.ASSETS)
            try:
                print("Opening local editions and saved puzzles...", flush=True)
                app.validate_assets()
                app.warnings.extend(warnings)
                install(app, refs)
                first_puzzle(library, store, runs=app.runs())
                app.catalogue()
                if port is None:
                    try:
                        http = server.LocalServer(app, 8787)
                    except OSError:
                        http = server.LocalServer(app, 0)
                else:
                    if not 0 <= port <= 65535:
                        raise ValueError("Choose a port from 0 to 65535")
                    http = server.LocalServer(app, port)
                with http:
                    save(address, canonical({"port": http.server_port, "instance": app.instance}))
                    launch(http.url, browser, serving=True)
                    print("Local only. Leave this window open. Press Ctrl+C to stop.", flush=True)
                    try:
                        http.serve_forever(poll_interval=0.2)
                    except KeyboardInterrupt:
                        print("\nSaving the current run and closing John Crossword.")
            finally:
                app.close()
    except InUse:
        launch(Client(home).url, browser)
