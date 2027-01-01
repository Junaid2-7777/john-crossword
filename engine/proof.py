"""Bind a formal report to its actual editions, projected views and starter checker."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from news.acquire import canonical
from news.edition import digest
from solver import referee

from . import formal

if TYPE_CHECKING:
    from .library import Library

_CHECKER = Path(__file__).resolve().parents[1] / "init" / "check_puzzle.py"
_ORIGINAL = "f58904bcb1d9f8ab0527a071b03c24d5f310ffdf72af5cc2318b51d5abd18d1b"


def _checker_digest():
    source = _CHECKER.read_bytes().replace(b"\r\n", b"\n")
    version = hashlib.sha256(source).hexdigest()
    if version != _ORIGINAL:
        raise ValueError("The supplied checker has changed")
    return version


def wire_check(puzzle: dict) -> dict:
    """Require a clean exit and the exact PASS line from the original script."""
    if not isinstance(puzzle, dict):
        raise ValueError("Expected a puzzle object")
    try:
        payload = json.dumps(
            puzzle, allow_nan=False, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ValueError("Expected a JSON puzzle") from exc

    try:
        version = _checker_digest()
        with TemporaryDirectory(prefix="john-check-") as folder:
            # The fixed relative input name keeps all temporary paths out of the transcript.
            filename = "puzzle.json"
            (Path(folder) / filename).write_bytes(payload)
            process = subprocess.run(
                [sys.executable, "-I", "-S", "-B", "-X", "utf8", str(_CHECKER), filename],
                cwd=folder,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                encoding="utf-8",
                timeout=30,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        _checker_digest()
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("Could not complete the original checker process") from exc
    if process.returncode != 0 or process.stdout.splitlines() != [f"PASS {filename}"]:
        raise ValueError("The original checker did not return PASS")
    label = puzzle["puzzle_id"]
    return {
        "puzzle_id": label
        if isinstance(label, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,80}", label)
        else "puzzle",
        "puzzle_digest": hashlib.sha256(payload).hexdigest(),
        "checker_digest": version,
        "status": "PASS",
    }


def _same(actual, expected, what):
    if canonical(actual) != canonical(expected):
        raise ValueError(f"Report differs from {what}")


def _check_training(report, training):
    if training is None:
        raise ValueError("The final report requires the original training report")
    formal.verify(training)
    if training["kind"] != "training":
        raise ValueError("Expected a training report")
    _same(report["training_digest"], training["digest"], "the training digest")
    _same(report["training_days"], training["days"], "the training dates")
    _same(report["frozen_state"], training["frozen_state"], "the fifth update")
    for key in ("seed", "sample_size"):
        _same(report["settings"][key], training["settings"][key], f"training {key}")


def _check_views(row, articles):
    puzzle = row["puzzle"]
    hashes = {}
    for who in referee.PERSONAS:
        audit = row["audits"][who]
        view = referee.project(puzzle, articles, who)
        hashes[who] = digest(view)
        _same(audit["view_hash"], hashes[who], f"the reading view for {who}")
        reading = view.pop("reading")
        board_hash = digest(view)
        _same(audit["board_hash"], board_hash, f"the masked board for {who}")
        # Even without replay, every excerpt must be available to this reader.
        for attempt in audit["attempts"]:
            excerpt = attempt["evidence"]
            if excerpt and not any(excerpt in text for story in reading for text in story.values()):
                raise ValueError(f"Evidence outside the reading view for {who}")
    return board_hash, hashes


def _check_board(row, edition, articles, by_id, settings, *, replay, check_wire):
    puzzle = row["puzzle"]
    puzzle_id = puzzle["puzzle_id"]
    # This repeats selection on the actual eligible variants. formal.verify has
    # already checked the emitted words against the recorded choice and traces.
    choice = edition.select(
        row["state_before"], seed=settings["seed"], sample_size=settings["sample_size"]
    )
    _same(row["choice"], choice, f"the reconstructed choice for {puzzle_id}")
    for word, slot in zip(puzzle["words"], choice["words"], strict=True):
        article = by_id[slot["article_id"]]
        source = {key: article[key] for key in ("title", "url", "published_date")}
        _same(word["source"], source, f"the article for {puzzle_id} {slot['id']}")
    board_hash, view_hashes = _check_views(row, articles)
    if replay:
        actual = edition.play(choice, puzzle_id=puzzle_id, isolated=True)
        for key in ("puzzle", "audits", "metrics"):
            _same(row[key], actual[key], f"isolated playback of {puzzle_id} ({key})")
    return {
        "puzzle_id": puzzle_id,
        "date": row["date"],
        "choice_id": choice["id"],
        "manifest_digest": choice["manifest_digest"],
        "puzzle_digest": digest(puzzle),
        "board_hash": board_hash,
        "view_hashes": view_hashes,
        "plays": len(puzzle["plays"]),
        "attempts": row["metrics"]["attempts"],
        "wire": wire_check(puzzle) if check_wire else None,
    }


def verify_sources(
    report: dict,
    library: Library,
    *,
    training: dict | None = None,
    replay: bool = False,
    recompile: bool = False,
    check_wire: bool = False,
) -> dict:
    """Verify each board against the library without writing or changing the report."""
    if isinstance(report, dict) and report.get("kind") == "audit":
        from . import followup

        if training is None:
            raise ValueError("Expected a training report")
        followup.verify(report, training)
    else:
        formal.verify(report)
    if any(type(flag) is not bool for flag in (replay, recompile, check_wire)):
        raise ValueError("Expected boolean verification flags")
    if report["kind"] == "finals":
        _check_training(report, training)
    days = list(report["days"])
    if recompile:
        library.verify_inputs(days, rebuild=True)
    receipts = []
    for row in report["rounds"]:
        day = row["date"]
        manifest = report["manifests"][day]
        edition = library.edition(day, budget=manifest["budget"])
        _same(manifest, edition.manifest, f"the library manifest for {day}")
        articles = edition.articles
        by_id = {article["id"]: article for article in articles}
        for result in (row, row["control"]) if "control" in row else (row,):
            receipts.append(
                _check_board(
                    result,
                    edition,
                    articles,
                    by_id,
                    report["settings"],
                    replay=replay,
                    check_wire=check_wire,
                )
            )
    plays = sum(item["plays"] for item in receipts)
    result = {
        "kind": report["kind"],
        "report_digest": report["digest"],
        "days": days,
        "puzzles": len(receipts),
        "plays": plays,
        "attempts": sum(item["attempts"] for item in receipts),
        "replay": replay,
        "replayed_plays": plays if replay else 0,
        "recompile": recompile,
        "check_wire": check_wire,
        "wire_checks": len(receipts) if check_wire else 0,
        "receipts": receipts,
    }
    result["digest"] = digest(result)
    return result
