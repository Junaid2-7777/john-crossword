"""One local owner per journal, including when a second launcher connects."""

from __future__ import annotations

import contextlib
import http.client
import json
import os
import secrets
import webbrowser
from pathlib import Path

from news.acquire import canonical, save

from . import jobs, server
from .history import History
from .library import DEVELOPMENT, ROOT, Library

DEFAULT_HOME = ROOT / ".local"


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

    def __init__(self, home: Path):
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
        except (KeyError, ValueError, OSError, http.client.HTTPException, AttributeError) as exc:
            raise InUse("The local worker is busy or still starting. Please try again shortly.") from exc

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


def launch(url: str, browser: bool):
    print(f"John Crossword   {url}", flush=True)
    if browser:
        try:
            if webbrowser.open(url, new=2):
                return
        except (webbrowser.Error, OSError):
            pass
        print("Open the local address above in a browser.", flush=True)


def first_puzzle(library: Library, store: History):
    """Use a real, fresh practice game in a checkout without published results."""
    if any(run["done"] for run in store.runs()):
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
            library = Library()
            store = History(home / "history.sqlite3")
            app = server.App(library, store)
            try:
                print("Opening local editions and saved puzzles...", flush=True)
                jobs.install_references(store, library)
                first_puzzle(library, store)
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
                    launch(http.url, browser)
                    print("Local only. Leave this window open. Press Ctrl+C to stop.", flush=True)
                    try:
                        http.serve_forever(poll_interval=0.2)
                    except KeyboardInterrupt:
                        print("\nSaving the current run and closing John Crossword.")
            finally:
                app.close()
    except InUse:
        launch(Client(home).url, browser)
