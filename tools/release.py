"""Maintainer commands for the immutable, locally replayable evidence in data/results."""

from __future__ import annotations

import argparse
import contextlib
import tempfile
from pathlib import Path
from time import monotonic

from engine import delivery, followup, formal, history, jobs, local, proof, suite
from engine.history import History
from engine.library import AUDIT, DEVELOPMENT, TRAINING, Library, final_dates
from engine.verification import record_check
from news.acquire import save
from tools import protocol

WORK = protocol.WORK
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
            # A valid gzip member can have different headers after a restart.
            # Use the normal bounded reader and verify the complete package.
            try:
                recovered = jobs._load_reference(library, key, ref, installing=False)
            except ValueError as exc:
                raise FileExistsError(f"Unindexed result already exists at {target}") from exc
            if recovered != package:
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
        check_replays(library, package)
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
            package_job(fresh, store, key, "ref-" + key)


def _evaluation(library: Library, store: History, key: str, config: dict, training: dict):
    """No new draw on restart. Replaying the prefix must reproduce every saved seal."""
    kind = config["kind"]
    if kind not in {"audit", "finals"} or config.get("training_digest") != training["digest"]:
        raise ValueError("Unrecognized evaluation or mismatched training")
    job = ensure_job(library, store, key, config)
    if job["status"] == "completed":
        return store.get(key, detail=True)["report"]
    start = monotonic()

    def elapsed():
        return round(job["elapsed"] + monotonic() - start, 3)

    def log(event):
        if event["event"] in {"sealed", "completed"}:
            store.seal(key, event)
            print(event["event"], event["puzzle_id"], event["date"], flush=True)

    try:
        editions = [library.edition(d, config["budget"]) for d in config["days"]]
        store.manifest(key, {e.manifest["date"]: e.manifest for e in editions})
        store.state(key, "running", elapsed=elapsed())
        if kind == "audit":
            report = followup.run(training, editions, on_event=log)
        else:
            report = formal.finals(training, editions, send_date=config["send_date"], on_event=log)
        for i, row in enumerate(report["rounds"], 1):
            if i <= job["done"]:
                if store.one(key, i)[0] != history.header(row):
                    raise ValueError("A saved evaluation result changed during recovery")
            else:
                store.add(key, row, elapsed())
        store.finish(key, elapsed=elapsed(), summary=report["summary"], report=report)
    except (Exception, KeyboardInterrupt) as exc:
        status = "interrupted" if isinstance(exc, KeyboardInterrupt) else "failed"
        store.state(key, status, elapsed=elapsed(), error=str(exc)[:320])
        raise
    return report


def _configured(kind, registration=None):
    if registration is None:
        registration = protocol.verify()
    if kind == "training":
        library = Library(allowed_days=TRAINING)
        config = jobs.configure({"kind": kind}, library)
        protocol.check_editions(registration, library, TRAINING)
        return library, config, None
    if kind not in {"audit", "finals"}:
        raise ValueError("Unregistered type of experiment")
    training = protocol.prerequisites(registration, audit=kind == "finals")
    send = protocol.send_date() if kind == "finals" else None
    days = final_dates(send) if send else AUDIT
    library = Library(allowed_days=(*TRAINING, *days))
    if library.days != (*TRAINING, *days):
        raise ValueError("Missing registered dates")
    protocol.check_editions(registration, library, days)
    config = {
        "kind": kind,
        "days": list(days),
        "budget": "full",
        "seed": 0,
        "sample_size": None,
        "trials": 1,
        "training_digest": training["digest"],
    }
    if send:
        config["send_date"] = send
        protocol.verify_inventory(library, send, registration=registration)
    return library, config, training


def official(store: History, kind: str):
    """Run the registered evaluation, prove it against disk and write only local files."""
    registration = protocol.verify()
    print(f"Registered protocol  {registration['digest']}", flush=True)
    library, config, parent = _configured(kind, registration)
    key = "official-" + kind
    if "ref-" + kind in jobs.references(library) and _existing(store, key) is None:
        raise FileExistsError("This reference exists. Use python run.py reproduce to replay it.")
    if kind == "training":
        report = run_job(library, store, key, config)["report"]
    else:
        report = _evaluation(library, store, key, config, parent)
    fresh = Library(allowed_days=library.days)
    ensure_job(fresh, store, key, config)
    with record_check(getattr(store, "ledger", None), "prove_" + kind) as checks:
        receipt = proof.verify_sources(
            report, fresh, training=parent, replay=True, recompile=True, check_wire=True
        )
        fields = ("digest", "report_digest", "wire_checks", "replayed_plays", "attempts")
        checks.append({k: receipt[k] for k in fields if k in receipt})
    if registration["digest"] != protocol.verify()["digest"]:
        raise ValueError("Registered procedure changed during evaluation")
    package_job(fresh, store, key, "ref-" + kind)
    checked = delivery._reference(fresh, kind)
    if checked["digest"] != report["digest"]:
        raise ValueError("Stored evaluation did not reproduce the original report")
    if kind in {"training", "finals"}:
        outputs = (
            delivery.small_files(report) if kind == "training" else delivery.small_files(parent, report)
        )
        for name, content in outputs.items():
            delivery.write(delivery.SUBMISSION / name, content)
    # The next stage treats this receipt as the publication checkpoint. An
    # interruption before all exports land must leave that stage unavailable.
    delivery.write(fresh.data / "results" / f"proof-{kind}.json", delivery.pretty(receipt))
    print(f"PASS  {receipt['wire_checks']} puzzles  {receipt['digest']}", flush=True)
    print(report["summary"]["explanation"])
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    bench = actions.add_parser("benchmark", help="Resume the paired practice runs")
    bench.add_argument("--budget", choices=(*BUDGETS, "all"), default="all")
    bench.add_argument("--publish", action="store_true", help="Save checked local reference files")
    for kind in ("training", "audit", "finals"):
        actions.add_parser(kind, help=f"Run or recover the registered {kind} and save the result")
    args = parser.parse_args(argv)
    with local.owner(WORK), contextlib.closing(local.open_history(WORK, "registered")) as store:
        if args.action == "benchmark":
            benchmark(store, BUDGETS if args.budget == "all" else [args.budget], publish=args.publish)
        else:
            official(store, args.action)


if __name__ == "__main__":
    main()
