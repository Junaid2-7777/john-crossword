"""Generate, export and independently verify the assignment's five plus three days."""

from __future__ import annotations

import json
from pathlib import Path

from news.acquire import canonical, save

from . import formal, jobs, proof
from .library import AUDIT, ROOT, TRAINING, Library, final_dates

SUBMISSION = ROOT / "submission"


def pretty(obj) -> bytes:
    """Export identical bytes from a fresh report or a sorted journal round trip."""
    return (
        json.dumps(obj, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2).encode() + b"\n"
    )


def write(path: Path, content: bytes):
    """Keep previous runs intact even when a caller reuses an export directory."""
    if path.exists():
        actual = path.read_bytes()
        if actual == content:
            return
        if path.suffix not in {".json", ".md"} or actual.replace(b"\r\n", b"\n") != content:
            raise FileExistsError(f"Refusing to overwrite a different result at {path}")
    else:
        save(path, content)


def small_files(training: dict, finals: dict | None = None):
    result = {"improvement.md": formal.improvement_log(training).encode()}
    if finals is not None:
        formal.verify(finals)
        if finals["kind"] != "finals" or finals["training_digest"] != training["digest"]:
            raise ValueError("The final choices belong to a different training run")
        for row in finals["rounds"]:
            puzzle = row["puzzle"]
            result[puzzle["puzzle_id"] + ".json"] = pretty(puzzle)
    return result


def export(report: dict, folder: Path, *, finals=None):
    if report["kind"] == "training":
        for name, content in small_files(report, finals).items():
            write(folder / name, content)
        if finals:
            write(folder / "finals.report.json", pretty(finals))
    write(folder / (report["kind"] + ".report.json"), pretty(report))
    if report["kind"] != "finals":
        for row in report["rounds"]:
            puzzle = row["puzzle"]
            write(folder / (puzzle["puzzle_id"] + ".json"), pretty(puzzle))


def _reference(library: Library, kind: str):
    bundle = jobs.read_bundle(library, "ref-" + kind)
    meta, report = bundle["meta"], bundle["report"]
    if not report or report["kind"] != kind or meta["kind"] != kind:
        raise ValueError(f"Expected a published {kind} report")
    # A valid rehearsal may have a capped reading budget or a sampled pool.
    # Reproduction always starts from the complete, isolated run below.
    settings = {"seed": 0, "sample_size": None, "isolated": True}
    expected = {
        "kind": kind,
        "days": report["days"],
        "budget": "full",
        "seed": settings["seed"],
        "sample_size": settings["sample_size"],
        "trials": 1,
    }
    config = {k: meta["config"][k] for k in expected if k in meta["config"]}
    if (
        library.identity(report["days"]) != meta["identity"]
        or canonical(config) != canonical(expected)
        or canonical(report["settings"]) != canonical(settings)
        or any(m["budget"] != "full" for m in report["manifests"].values())
        or canonical(meta.get("manifests")) != canonical(report["manifests"])
        or canonical(meta.get("summary")) != canonical(report["summary"])
    ):
        raise ValueError(f"Published {kind} differs from the locked settings or saved evidence")
    return report


def originals(library: Library):
    training = _reference(library, "training")
    finals = _reference(library, "finals")
    if (
        tuple(training["days"]) != TRAINING
        or tuple(finals["days"]) != final_dates(finals["send_date"])
        or training["digest"] != finals["training_digest"]
    ):
        raise ValueError("Published reports do not match the evaluation schedule")
    return training, finals


def compare_files(training, finals, folder=SUBMISSION):
    for name, content in small_files(training, finals).items():
        if (folder / name).read_bytes().replace(b"\r\n", b"\n") != content:
            raise ValueError(f"{name} differs from the engine output")


def verify(library: Library, *, folder=SUBMISSION, progress=print, on_checked=None):
    """Rebuild the editor and reader evidence as well as the checked wire files."""
    training, finals = originals(library)
    compare_files(training, finals, folder)
    results = {}
    pairs = [(training, None)]
    if "ref-audit" in jobs.references(library):
        audit = _reference(library, "audit")
        if tuple(audit["days"]) != AUDIT:
            raise ValueError("Unexpected follow-up dates")
        pairs.append((audit, training))
    pairs.append((finals, training))
    for report, parent in pairs:
        kind = report["kind"]
        progress(f"Checking {kind} against the articles, blind readers and original checker...")
        results[kind] = proof.verify_sources(
            report, library, training=parent, replay=True, recompile=True, check_wire=True
        )
        result = results[kind]
        if on_checked:
            on_checked(kind, result)
        progress(
            f"PASS  {result['wire_checks']} boards, {result['replayed_plays']} plays, "
            f"{result['attempts']} attempts. Proof {result['digest']}"
        )
    return results


def reproduce(library: Library, *, on_event=None):
    """Run from initial counts, then require exact equality with both reports."""
    training, finals = originals(library)
    rerun = formal.train([library.edition(day) for day in TRAINING], on_event=on_event)
    if rerun["digest"] != training["digest"]:
        raise ValueError("Replayed training run differs from the published run")
    last = formal.finals(
        rerun,
        [library.edition(day) for day in finals["days"]],
        send_date=finals["send_date"],
        on_event=on_event,
    )
    if last["digest"] != finals["digest"]:
        raise ValueError("Replayed final run differs from the published run")
    for row in last["rounds"]:
        proof.wire_check(row["puzzle"])
    return rerun, last
