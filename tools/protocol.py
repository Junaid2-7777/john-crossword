"""Record the evaluation choices before any reserved article is retrieved."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import date, datetime

from creator import policy, syntax, validation
from engine import delivery, followup, jobs, local, proof
from engine.library import (
    ASSUMED_SEND,
    AUDIT,
    DATA,
    DEVELOPMENT,
    FIRST_FINALS,
    ROOT,
    TRAINING,
    Library,
    code_manifest,
    final_dates,
)
from news import acquire
from news.acquire import canonical
from news.edition import ATTRIBUTION, digest
from solver import reader, referee

DOCUMENT = ROOT / "docs" / "experiment.json"
COVERAGE = ROOT / "docs" / "build" / "date_decision.json"
# Preparation, registration and release must never overlap. The OS releases
# this lock if the process dies. Acquiring it does not open the journal.
WORK = ROOT / ".work" / "registration"
EARLIER_SEND = "2027-01-02"
SENDS = (ASSUMED_SEND, EARLIER_SEND)
WINDOW = {
    "primary": ASSUMED_SEND,
    "backup": EARLIER_SEND,
    "primary_date": final_dates(ASSUMED_SEND)[-1],
    "backup_date": final_dates(EARLIER_SEND)[-1],
    "timezone": "Asia/Kolkata",
    "first_index_at_or_after": "04:30",
    "last_index_if_needed": "04:50",
    "page_versions": "independent_cache_per_check_frozen_at_actual_index_time",
    "cutoff": "published_and_updated_at_or_before_retrieved_at",
    "backup_reasons": ["no_index", "incomplete_edition", "no_eligible_grid"],
    "choose_by": "availability_and_construction_before_selection_and_play",
}
EVIDENCE = tuple(f"ref-practice-{name}-10000" for name in ("10", "100", "full"))


def _file_hash(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def configuration():
    """The code manifest covers the complete chooser, reader and data pipeline."""
    return {
        "version": 3,
        "status": "frozen_before_collection",
        "frozen": True,
        "dates": {
            "development": list(DEVELOPMENT),
            "training": list(TRAINING),
            "audit": list(AUDIT),
            "finals": list(final_dates(ASSUMED_SEND)),
            "conditional_finals": list(final_dates(EARLIER_SEND)),
        },
        "delivery_window": WINDOW,
        "requirements": {
            "size": validation.SIZE,
            "entries": validation.WORD_COUNT,
            "answer_length": [3, 9],
            "topics": list(validation.TOPICS),
            "target": [5, 6],
            "rounds": len(TRAINING),
            "final_count": 3,
            "unique_events": 8,
        },
        "news": {
            "credit": ATTRIBUTION,
            "index": acquire.BASE + "/news/{yyyy}/{mm}/{dd}/index.md",
            "inventory": "all_indexed_articles_passing_eligibility",
            "archive_absence": {"http_status": [404, 410], "confirmations": 2, "past_dates_only": True},
            "live_absence": "incomplete_edition",
            "same_published_and_updated_ist_day": True,
            "requests": {"concurrent": 1, "minimum_interval_seconds": 1.25},
            "syntax": syntax.PARSER,
            "syntax_device": "cpu",
        },
        "reader": {
            "method": "stateless_span_retrieval",
            "views": {
                person: {"full_topic": topic, "consecutive_misses": limit}
                for person, (topic, limit) in referee._RULES.items()
            },
            "other_access": "all_headlines",
            "max_attempts_per_slot": 1,
            "feedback": ["hit", "stop"],
            "crossings": "own_confirmed_letters",
            "score_weights": {"coverage": 0.6, "proximity": 0.25, "capital": 0.10, "headline": 0.05},
            "min_score": reader.MIN_SCORE,
            "min_lead": reader.MIN_LEAD,
            "isolated": True,
        },
        "creator": {
            "initial_state": policy.initial_state(),
            "update_after": [1, 2, 3, 4, 5],
            "evidence": "reached_adaptive_training_attempts_only",
            "budget": "full",
            "search": Library(allowed_days=()).settings,
            "selection_seed": 0,
            "sample_size": None,
            "clues_per_answer_max": 2,
            "style": "source_span_rules_only",
            "sparse_edition": "first_usable_tier_before_selection",
            "loss": "mean_expected_distance_plus_half_worst",
            "retain_development_counts": False,
        },
        "comparison": {
            "control_round": 0,
            "matched_training_rounds": [2, 3, 4, 5],
            "primary": "adaptive_minus_control_mean_distance_to_5_or_6",
            "audit_round": 5,
            "final_round": 5,
            "seal_all_audit_choices_before_play": True,
            "seal_all_final_choices_before_play": True,
            "updates_on_evaluation": 0,
            "rerolls": 0,
        },
        "engine": code_manifest(),
        "procedure": {
            name: _file_hash(ROOT / name)
            for name in (
                "tools/protocol.py",
                "tools/release.py",
                "tools/prepare.py",
                "engine/delivery.py",
                "engine/jobs.py",
                "engine/history.py",
            )
        },
    }


def benchmark_evidence(library):
    """Check all three prior schedules and identify each by its content."""
    from tools.release import practice

    records = {}
    for key in EVIDENCE:
        bundle = jobs.read_bundle(library, key)
        meta = bundle["meta"]
        if (
            meta["identity"] != library.identity(DEVELOPMENT)
            or meta["status"] != "completed"
            or meta["config"] != practice(library, key.split("-")[2])
            or meta["total"] != meta["done"]
            or meta["total"] != meta["summary"]["pairs"]
        ):
            raise ValueError(f"Incorrect scale evidence for {key}")
        records[key] = {
            "digest": bundle["digest"],
            "pairs": meta["total"],
            "plays": meta["plays"],
            "attempts": meta["attempts"],
        }
    return records


def _as_record(spec):
    return {**spec, "digest": digest(spec)}


def _read_record(path):
    record = json.loads(path.read_bytes())
    if not isinstance(record, dict) or record.pop("digest", None) != digest(record):
        raise ValueError(f"{path.name} has been modified")
    return record


def _now():
    return datetime.now(acquire.IST)


def _observed(stamp):
    if not isinstance(stamp, str):
        raise ValueError("Missing IST timestamp")
    instant = datetime.fromisoformat(stamp)
    if instant.utcoffset() != acquire.IST.utcoffset(None):
        raise ValueError("Expected a timestamp in IST")
    if instant > _now():
        raise ValueError("A recorded event cannot be in the future")
    return instant


def check_collection(registration, stamp):
    """Only the selected evaluation inputs must postdate the public registration."""
    if _observed(stamp) <= _observed(registration["registered_at_ist"]):
        raise ValueError("Reserved input was collected before or at registration")


def check_archive(registration, day, retrieved):
    """An archive must be closed before its index is collected, even without gaps."""
    if day == WINDOW["primary_date"]:
        raise ValueError("The primary date requires a live inventory")
    check_collection(registration, retrieved)
    acquire.check_archive_date(day, retrieved)
    if day == WINDOW["backup_date"] and _observed(retrieved) <= backup_after(registration):
        raise ValueError("The backup index must follow the second unsuccessful inventory")


def check_edition(registration, day, pack):
    stamp = pack["retrieved_at"]
    if day == WINDOW["primary_date"]:
        check_collection(registration, stamp)
        if pack.get("coverage_through") != stamp:
            raise ValueError("The primary edition requires its original index cutoff")
    else:
        check_archive(registration, day, stamp)
        if "coverage_through" in pack:
            raise ValueError("A closed edition cannot use a live cutoff")


def check_editions(registration, library, days):
    for day in days:
        check_edition(registration, day, library.day(day).pack)


def ensure_unopened(cache, data):
    """Refuse a retrospective lock if a reserved edition is already here."""
    if (cache / "inventory").exists() or (data.parent / "docs/build/date_decision.json").exists():
        raise ValueError("Found a date decision or inventory check before the evaluation was registered")
    reserved = (*TRAINING, *AUDIT, *FIRST_FINALS, WINDOW["primary_date"], WINDOW["backup_date"])
    for day in reserved:
        if (cache / day).exists() or any(
            (data / kind / f"{day}.json.gz").exists() for kind in ("news", "banks", "syntax")
        ):
            raise ValueError(f"Found {day} before the evaluation was registered")


def seal():
    if DOCUMENT.exists() and json.loads(DOCUMENT.read_bytes()).get("frozen"):
        return verify()
    ensure_unopened(acquire.CACHE, DATA)
    library = Library(allowed_days=DEVELOPMENT)
    evidence = benchmark_evidence(library)
    library.verify_inputs(DEVELOPMENT, rebuild=True)
    ensure_unopened(acquire.CACHE, DATA)
    registration = _as_record(
        {
            **configuration(),
            "registered_at_ist": acquire.stamp(),
            "practice_identity": library.identity(DEVELOPMENT),
            "evidence": evidence,
        }
    )
    _observed(registration["registered_at_ist"])
    if DOCUMENT.exists():
        draft = json.loads(DOCUMENT.read_bytes())
        if draft.get("status") != "planning_only" or draft.get("frozen") is not False:
            raise FileExistsError("Unknown prior registration")
        draft_copy = DOCUMENT.read_bytes().replace(b"\r\n", b"\n")
        delivery.write(DOCUMENT.parent / "research" / "proposal.json", draft_copy)
    acquire.save(DOCUMENT, delivery.pretty(registration))
    return registration


def verify():
    record = _read_record(DOCUMENT)
    library = Library(allowed_days=DEVELOPMENT)
    expected = {
        **configuration(),
        "registered_at_ist": record.get("registered_at_ist"),
        "practice_identity": library.identity(DEVELOPMENT),
        "evidence": benchmark_evidence(library),
    }
    _observed(record.get("registered_at_ist"))
    if canonical(record) != canonical(expected):
        raise ValueError("Registered engine, parameters or benchmark records changed")
    return _as_record(record)


def _window(attempts):
    """Use only inventory outcomes. The choice must precede the first final play."""
    if not isinstance(attempts, list) or not 1 <= len(attempts) <= 2:
        raise ValueError("Supply one successful check or two ordered checks")
    for i, item in enumerate(attempts):
        if not isinstance(item, dict) or set(item) != {
            "checked_at",
            "date",
            "reason",
            "index_count",
            "index_hash",
            "articles",
            "pool_digest",
        }:
            raise ValueError("Only source availability and construction data may set the date")
        if item["date"] != WINDOW["primary_date"]:
            raise ValueError("Invalid date check")
        if not isinstance(item["checked_at"], str):
            raise ValueError("Missing the inventory check time")
        when = datetime.fromisoformat(item["checked_at"])
        if when.tzinfo is None or when.utcoffset() != acquire.IST.utcoffset(None):
            raise ValueError("Record the date check in IST")
        threshold = WINDOW["first_index_at_or_after" if not i else "last_index_if_needed"]
        if when.date() != date.fromisoformat(item["date"]) or when.strftime("%H:%M") < threshold:
            raise ValueError("Inventory check was too early")
        if i and datetime.fromisoformat(attempts[0]["checked_at"]) >= when:
            raise ValueError("Unordered inventory checks")
        for k in ("articles", "index_count"):
            if type(item[k]) is not int or item[k] < 0:
                raise ValueError("Expected nonnegative article counts")
        if item["articles"] > item["index_count"]:
            raise ValueError("Too many accepted articles")
        if item["reason"] == "incomplete_edition" and item["articles"] == item["index_count"]:
            raise ValueError("An incomplete edition must have at least one missing article")
        if item["reason"] == "no_index":
            if item["index_count"] or item["index_hash"] is not None:
                raise ValueError("Inconsistent index check")
        elif (
            not item["index_count"]
            or not isinstance(item["index_hash"], str)
            or len(item["index_hash"]) != 64
            or any(c not in "0123456789abcdef" for c in item["index_hash"])
        ):
            raise ValueError("Inconsistent index check")
        if item["reason"] == "eligible":
            pool = item["pool_digest"]
            if (
                i != len(attempts) - 1
                or item["articles"] < 8
                or not isinstance(pool, str)
                or len(pool) != 64
                or any(c not in "0123456789abcdef" for c in pool)
            ):
                raise ValueError("The first valid inventory must be used")
        elif item["reason"] not in WINDOW["backup_reasons"] or item["pool_digest"] is not None:
            raise ValueError("Unsupported reason for changing the send date")
    primary = attempts[-1]["reason"] == "eligible"
    if not primary and len(attempts) != 2:
        raise ValueError("Check the later inventory before changing the send date")
    return {"attempts": attempts, "send_date": SENDS[0 if primary else 1]}


def record_window(attempts, path=None):
    path = COVERAGE if path is None else path
    record = _as_record(_window(attempts))
    delivery.write(path, delivery.pretty(record))
    return record


def _decision(path=None):
    path = COVERAGE if path is None else path
    data = _read_record(path)
    if data != _window(data["attempts"]):
        raise ValueError("Unsupported send date")
    return data


def send_date(path=None):
    return _decision(path)["send_date"]


def check_inventory_times(registration):
    decision = _decision()
    for item in decision["attempts"]:
        check_collection(registration, item["checked_at"])
    return decision


def backup_after(registration):
    """Check the contingency before opening a backup cache or requesting a page."""
    decision = check_inventory_times(registration)
    if decision["send_date"] != EARLIER_SEND:
        raise ValueError("The registered decision does not authorize the backup edition")
    return _observed(decision["attempts"][-1]["checked_at"])


def verify_inventory(library, send, *, registration=None):
    """The primary day must use the first eligible news snapshot and its complete search."""
    registration = verify() if registration is None else registration
    decision = check_inventory_times(registration)
    if decision["send_date"] != send:
        raise ValueError("Finals differ from the registered submission date")
    if send == EARLIER_SEND:
        check_editions(registration, library, (WINDOW["backup_date"],))
        return
    inventory = decision["attempts"][-1]
    day = inventory["date"]
    pack = library.day(day).pack
    manifest = library.edition(day).manifest
    if (
        manifest["pool_digest"] != inventory["pool_digest"]
        or len(manifest["article_ids"]) != inventory["articles"]
        or len(pack["articles"]) != inventory["articles"]
        or pack["index_count"] != inventory["index_count"]
        or pack["index_hash"] != inventory["index_hash"]
        or pack.get("coverage_through") != inventory["checked_at"]
        or pack["retrieved_at"] != inventory["checked_at"]
    ):
        raise ValueError("The final edition changed after the availability check")


def _board_receipt(row):
    puzzle, choice, audits = row["puzzle"], row["choice"], row["audits"]
    key, stamp = puzzle["puzzle_id"], digest(puzzle)
    (board_hash,) = {audit["board_hash"] for audit in audits.values()}
    return {
        "puzzle_id": key,
        "date": row["date"],
        "choice_id": choice["id"],
        "manifest_digest": choice["manifest_digest"],
        "puzzle_digest": stamp,
        "board_hash": board_hash,
        "view_hashes": {who: audit["view_hash"] for who, audit in audits.items()},
        "plays": len(puzzle["plays"]),
        "attempts": row["metrics"]["attempts"],
        "wire": {
            "puzzle_id": key,
            "puzzle_digest": stamp,
            "checker_digest": proof._ORIGINAL,
            "status": "PASS",
        },
    }


def expected_receipt(report):
    """Compare a saved proof to the report without selecting or playing any puzzle."""
    boards = [
        _board_receipt(item) for row in report["rounds"] for item in (row, row.get("control")) if item
    ]
    plays = sum(board["plays"] for board in boards)
    return _as_record(
        {
            "kind": report["kind"],
            "report_digest": report["digest"],
            "days": report["days"],
            "puzzles": len(boards),
            "plays": plays,
            "attempts": sum(board["attempts"] for board in boards),
            "replay": True,
            "replayed_plays": plays,
            "recompile": True,
            "check_wire": True,
            "wire_checks": len(boards),
            "receipts": boards,
        }
    )


def prerequisites(registration, *, audit):
    """An indexed report alone may be the result of interrupted publication."""
    library = Library(allowed_days=(*TRAINING, *AUDIT) if audit else TRAINING)
    refs = jobs.references(library)
    if "ref-training" not in refs:
        raise ValueError("Complete and verify the five training rounds first")
    if audit and "ref-audit" not in refs:
        raise ValueError("Missing follow-up comparison")

    def finished(kind, days):
        report = delivery._reference(library, kind)
        if tuple(report["days"]) != days:
            raise ValueError(f"Unexpected {kind} schedule")
        check_editions(registration, library, days)
        path = library.data / "results" / f"proof-{kind}.json"
        if not path.is_file():
            raise ValueError(f"Missing {kind} proof. Resume with python -m tools.release {kind}")
        if canonical(json.loads(path.read_bytes())) != canonical(expected_receipt(report)):
            raise ValueError(f"The saved {kind} receipt differs from its report")
        return report

    training = finished("training", TRAINING)
    if audit:
        followup.verify(finished("audit", AUDIT), training)
    return training


def verify_delivery(library, receipts):
    """Match the checked submissions to the earlier protocol, snapshots and proof receipts."""
    registration = verify()
    if set(receipts) != {"training", "audit", "finals"}:
        raise ValueError("The training run, two-day follow-up and final run are required")
    for kind, receipt in receipts.items():
        path = library.data / "results" / f"proof-{kind}.json"
        saved = json.loads(path.read_bytes())
        if canonical(saved) != canonical(receipt):
            raise ValueError(f"Replayed evidence differs from the saved {kind} receipt")
    finals = delivery._reference(library, "finals")
    send = finals["send_date"]
    verify_inventory(library, send, registration=registration)
    check_editions(registration, library, (*TRAINING, *AUDIT, *final_dates(send)))
    return registration["digest"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "check"))
    args = parser.parse_args(argv)
    if args.action == "seal":
        with local.owner(WORK):
            result = seal()
    else:
        result = verify()
    print("Registered protocol", result["digest"], result["registered_at_ist"])


if __name__ == "__main__":
    main()
