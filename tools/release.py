"""Maintainer commands for the immutable, locally replayable evidence in data/results."""

from __future__ import annotations

import argparse
import contextlib
import tempfile
from pathlib import Path

from engine import delivery, history, jobs, local, suite
from engine.history import History
from engine.library import DEVELOPMENT, ROOT, Library
from news.acquire import save

WORK = ROOT / ".work" / "release"
BUDGETS = ("full", "10", "100")
TRIALS = 10_000


def practice(library: Library, budget: str) -> dict:
    if tuple(library.days) != DEVELOPMENT:
        raise ValueError("The scale experiment requires exactly the ten practice dates")
    return jobs.configure(
        {
            "kind": "suite",
            "block": "all",
            "budget": budget,
            "trials": TRIALS,
            "seed": 0,
            "sample_size": 16,
            "refresh": 25,
        },
        library,
    )


def _existing(store: History, key: str):
    try:
        return store.get(key)
    except LookupError:
        return None


def ensure_job(library: Library, store: History, key: str, config: dict):
    """Resume only an exact match. An interruption cannot roll new choices."""
    identity = library.identity(config["days"])
    total = jobs.count(config) if config["kind"] == "suite" else len(config["days"])
    previous = _existing(store, key)
    if previous is None:
        store.create(key, config, identity, total)
        return store.get(key)
    if (
        previous["identity"] != identity
        or previous["config"] != config
        or previous["source"] != "local"
        or previous["total"] != total
    ):
        raise ValueError(f"Incompatible checkpoint for {key}")
    return previous


def _progress(event):
    if event["status"] == "completed" or (
        event["phase"] in {"training", "practice"} and event["done"] and event["done"] % 500 == 0
    ):
        print(
            f"{event['id']}  {event['done']:,}/{event['total']:,} boards  "
            f"{event['plays']:,} plays  {event['attempts']:,} attempts  {event['elapsed']:,.1f}s",
            flush=True,
        )


def run_job(library: Library, store: History, key: str, config: dict, *, progress=_progress):
    job = ensure_job(library, store, key, config)
    if job["status"] != "completed":
        print(f"{key}  {job['identity']}  starting at {job['done']:,}", flush=True)
        job = jobs.Session(library, store, key, on_progress=progress).execute()
        if job["status"] != "completed":
            raise RuntimeError(job["error"] or job["status"])
    return store.get(key, detail=True)


def _check_suite(store: History, key: str, package: dict):
    """Rebuild the summary from all raw journal rows and check each public header."""
    count = plays = attempts = 0
    totals = suite.SuiteSummary()
    for row, view in zip(store.stream(key), history.reference_headers(package), strict=True):
        if history.header(row) != view:
            raise ValueError(f"Round header differs from record at {key} / {count + 1}")
        totals.add(row)
        count += 1
        plays += view["plays"]
        attempts += view["attempts"]
    meta = package["meta"]
    if (
        count != meta["total"]
        or plays != meta["plays"]
        or attempts != meta["attempts"]
        or totals.report() != meta["summary"]
    ):
        raise ValueError(f"Inconsistent benchmark totals for {key}")


def _publish_data(library: Library, package: dict):
    """Read back a staged index and archive. Commit the archive before the public index."""
    meta = package["meta"]
    ref = {
        "id": meta["id"],
        "days": meta["config"]["days"],
        "identity": meta["identity"],
        "digest": package["digest"],
    }
    key = ref["id"]
    if not key.startswith("ref-") or not key.isascii() or not key.replace("-", "").isalnum():
        raise ValueError("Invalid result name")
    if ref["identity"] != library.identity(ref["days"]):
        raise ValueError("The result does not belong to the current engine and inputs")
    root = library.data / "results"
    existing = jobs.references(library)
    if key in existing:
        if existing[key] != ref:
            raise FileExistsError(f"Different result already published for {key}")
        jobs.read_bundle(library, key)
        return
    target = root / f"{key}.json.gz"
    with tempfile.TemporaryDirectory(dir=library.data) as folder:
        staging = Path(folder)
        path = staging / "results" / target.name
        jobs.write_bundle(path, package)
        save(path.parent / "index.json", delivery.pretty({"runs": [ref]}))
        staged = jobs.read_bundle(Library(staging), key)
        if staged != package:
            raise ValueError("Encoded result differs from original")
        if target.exists():
            # Recovery after an interruption between the two atomic writes.
            if path.read_bytes() != target.read_bytes():
                raise FileExistsError(f"Unindexed result already exists at {target}")
        else:
            save(target, path.read_bytes())
        if jobs.references(library) != existing:
            raise ValueError("The published index changed during verification")
        save(root / "index.json", delivery.pretty({"runs": [*existing.values(), ref]}))
    jobs.read_bundle(library, key)


def package_job(library: Library, store: History, key: str, reference: str):
    package = jobs.bundle(store, key, reference)
    if package["meta"]["kind"] == "suite":
        _check_suite(store, key, package)
    _publish_data(library, package)
    print(f"{reference}  {package['digest']}", flush=True)
    return package


def check_replays(library: Library, package: dict, positions=None):
    """Validate a release import and its stored decision, scores and trace hash."""
    key = package["meta"]["id"]
    total = package["meta"]["total"]
    if positions is None:
        positions = (1, min(total, 5), min(total, 251), max(1, total // 2), total)
    with contextlib.closing(History(":memory:")) as fresh:
        fresh.install(package)
        for position in sorted(set(positions)):
            result = jobs.resolve(library, fresh, key, position)
            if result["header"]["position"] != position:
                raise ValueError(f"Replay position mismatch for {key}")
            print(f"Replay  {key}  {position:,}  {result['choice']['id'][:16]}", flush=True)


def benchmark(store: History, budgets, *, publish=False):
    for budget in budgets:
        library = Library(allowed_days=DEVELOPMENT)
        config = practice(library, budget)
        key = f"practice-{budget}-{TRIALS}"
        job = run_job(library, store, key, config)
        paired = job["summary"]["matched"]
        print(
            f"{key}  {job['plays']:,} plays  {job['attempts']:,} attempts  "
            f"distance {paired['adaptive']['mean_distance']:.5f}  "
            f"control {paired['control']['mean_distance']:.5f}  "
            f"delta {paired['mean_distance_delta']:+.5f}",
            flush=True,
        )
        if publish:
            # A fresh library prevents an edited file from entering the reference.
            fresh = Library(allowed_days=DEVELOPMENT)
            ensure_job(fresh, store, key, config)
            data = jobs.bundle(store, key, "ref-" + key)
            check_replays(fresh, data)
            _check_suite(store, key, data)
            _publish_data(fresh, data)
            print(f"Saved {data['meta']['id']}  {data['digest']}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    bench = actions.add_parser("benchmark", help="Resume the paired practice runs")
    bench.add_argument("--budget", choices=(*BUDGETS, "all"), default="all")
    bench.add_argument("--publish", action="store_true", help="Save checked local reference files")
    args = parser.parse_args()
    with local.owner(WORK), contextlib.closing(History(WORK / "history.sqlite3")) as store:
        if args.action == "benchmark":
            benchmark(store, BUDGETS if args.budget == "all" else [args.budget], publish=args.publish)


if __name__ == "__main__":
    main()
