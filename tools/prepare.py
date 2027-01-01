"""Prepare the registered news editions. This command never selects or plays a puzzle."""

from __future__ import annotations

import argparse
import json
import time
from functools import lru_cache

from creator import bank, syntax
from engine import delivery, local
from engine.edition import Edition
from engine.library import AUDIT, FIRST_FINALS, TRAINING, Library, final_dates
from news import acquire, edition
from tools import protocol

STAGES = {"training": TRAINING, "audit": AUDIT, "first": FIRST_FINALS}


@lru_cache(maxsize=1)
def _site():
    return acquire.Site(1.25)


@lru_cache(maxsize=1)
def _parser():
    return syntax.pipeline()


def _assemble(pack):
    """Derive the syntax, wording and article pool with no player in the loop."""
    edition.verify(pack)
    name = pack["date"] + ".json.gz"
    analysis = syntax.load(pack) if (syntax.ROOT / name).is_file() else syntax.parse(pack, _parser())
    syntax.verify(pack, analysis)
    clues = bank.load(pack) if (bank.ROOT / name).is_file() else bank.compile_bank(pack, analysis)
    bank.verify(pack, clues)
    if clues["analysis_digest"] != analysis["digest"]:
        raise ValueError("Analysis and bank do not belong together")
    try:
        pool = Edition(pack, clues, budget="full", **Library(allowed_days=()).settings).pool
    except ValueError as exc:
        if str(exc).startswith("No valid layout for "):
            return None
        raise
    # When resuming, never overwrite a previously sealed snapshot.
    if not (edition.PACKS / name).is_file():
        edition.store(pack)
    if not (syntax.ROOT / name).is_file():
        syntax.store(pack, analysis)
    if not (bank.ROOT / name).is_file():
        bank.store(pack, clues)
    print(
        pack["date"],
        "indexed",
        pack["index_count"],
        "accepted",
        len(pack["articles"]),
        "inputs",
        pack["digest"],
        clues["digest"],
        flush=True,
    )
    return pool.digest


def _archive_receipt(day, registration):
    """Return a completed sweep's fingerprint, or None if pages still need collecting."""
    home = acquire.CACHE / day
    index = home / "index.json"
    receipt = home / "acquisition.json"
    if not index.is_file():
        if receipt.exists() or (home / "articles").exists():
            raise ValueError("Archive evidence has lost its original index")
        return None
    snapshot = json.loads(index.read_bytes())
    if not isinstance(snapshot, dict) or snapshot.get("date") != day:
        raise ValueError("Wrong archive index date")
    protocol.check_archive(registration, day, snapshot.get("retrieved"))
    rows = snapshot.get("rows")
    if not isinstance(rows, list) or any(
        not isinstance(row, dict) or not isinstance(row.get("link"), str) for row in rows
    ):
        raise ValueError("Invalid archive rows")
    links = [row["link"] for row in rows]
    if (
        not links
        or len(set(links)) != len(links)
        or any(not edition.STORY.fullmatch(acquire.BASE + link) for link in links)
    ):
        raise ValueError("Invalid archive index")
    if not receipt.is_file():
        return None
    report = json.loads(receipt.read_bytes())
    if not isinstance(report, dict) or report.get("date") != day:
        raise ValueError("Wrong archive receipt date")
    # During an interrupted recheck acquire() leaves just a start marker.
    started = set(report) == {"date", "started"}
    recorded = protocol._observed(report.get("started" if started else "finished"))
    if recorded < protocol._observed(snapshot["retrieved"]):
        raise ValueError("Archive receipt predates its index")
    if started:
        return None
    missing = {link for link in links if not acquire.story_path(home, link).is_file()}
    errors = report.get("errors")
    if (
        type(report.get("requested")) is not int
        or report["requested"] != len(links)
        or not isinstance(errors, list)
        or any(
            not isinstance(row, list) or len(row) != 2 or not all(isinstance(x, str) for x in row)
            for row in errors
        )
        or len(errors) != len(missing)
        or {row[0] for row in errors} != missing
    ):
        raise ValueError("Archive receipt differs from the saved pages")
    if "unavailable" in report or "index_digest" in report:
        # edition.build independently checks the index and both HTTP responses.
        if (
            not missing
            or not report.get("unavailable")
            or report.get("index_digest") != edition.digest(snapshot)
        ):
            raise ValueError("Invalid archive absence evidence")
    elif missing:
        return None
    return edition.digest([snapshot, report])


def _collect_archive(day, registration):
    home = acquire.CACHE / day
    checkpoint = home / "closed.json"
    receipt = _archive_receipt(day, registration)
    if receipt is None:
        if checkpoint.exists():
            raise ValueError("A closed archive lost its completed sweep")
        acquire.acquire(_site(), day, archived=True)
        receipt = _archive_receipt(day, registration)
        if receipt is None:
            raise ValueError(f"Unresolved archive pages for {day}. Resume the same preparation command.")
    pack = edition.build(day, cache=acquire.CACHE, archived=True)
    # Parsing can outlive a process. Pin even unparsed inputs before starting it.
    record = protocol._as_record({"date": day, "sweep": receipt, "edition": pack["digest"]})
    delivery.write(checkpoint, delivery.pretty(record))
    return pack


def _prepare_day(day, registration):
    if day == protocol.WINDOW["primary_date"]:
        raise ValueError("The primary date requires a live inventory")
    if day == protocol.WINDOW["backup_date"]:
        # Retrieval stamps have one-second resolution. A slow 404 followed by
        # an immediate archive response could otherwise carry the same stamp.
        after = protocol.backup_after(registration)
        delay = 1 - (protocol._now() - after).total_seconds()
        if delay > 0:
            time.sleep(delay)
            if protocol._now().replace(microsecond=0) <= after:
                raise ValueError("Wait for the clock to advance past the second inventory")
    if (edition.PACKS / f"{day}.json.gz").is_file():
        pack = edition.load(day)
    else:
        pack = _collect_archive(day, registration)
    protocol.check_edition(registration, day, pack)
    if not _assemble(pack):
        raise ValueError(f"The registered search produced no eligible grid for {day}")


def _cache(retry):
    return acquire.CACHE / "inventory" / ("second" if retry else "first")


def _inventory(*, retry, registration):
    """An attempt owns one immutable index and all its article versions, even after restart."""
    day = protocol.WINDOW["primary_date"]
    cache = _cache(retry)
    home = cache / day
    result = {
        "checked_at": None,
        "date": day,
        "reason": "no_index",
        "index_count": 0,
        "index_hash": None,
        "articles": 0,
        "pool_digest": None,
    }
    if (edition.PACKS / f"{day}.json.gz").is_file():
        pack = edition.load(day)
    else:
        if not (home / "acquisition.json").is_file():
            site = _site()
            try:
                # Resuming an interrupted crawl reuses only this attempt's saved pages.
                acquire.acquire(site, day, cache=cache)
            except ValueError as exc:
                if str(exc) in {"HTTP 404", "HTTP 410"} or str(exc).startswith(
                    "No dated original story links"
                ):
                    return {**result, "checked_at": acquire.stamp()}
                raise
            except RuntimeError as exc:
                if not str(exc).startswith("Publisher unavailable for "):
                    raise
                if not (home / "index.json").is_file():
                    return {**result, "checked_at": acquire.stamp()}
        pack = edition.build(day, cache=cache, allow_partial=True, as_indexed=True)
    if pack.get("coverage_through") != pack["retrieved_at"]:
        raise ValueError("An inventory requires article versions as of the original index")
    protocol.check_collection(registration, pack["retrieved_at"])
    result["checked_at"] = pack["retrieved_at"]
    result["index_count"] = pack["index_count"]
    result["index_hash"] = pack["index_hash"]
    result["articles"] = len(pack["articles"])
    if pack["excluded"].get("missing"):
        result["reason"] = "incomplete_edition"
    elif result["articles"] < 8:
        result["reason"] = "no_eligible_grid"
    else:
        result["pool_digest"] = _assemble(pack)
        result["reason"] = "eligible" if result["pool_digest"] else "no_eligible_grid"
    return result


def window(registration):
    if protocol.COVERAGE.exists():
        return protocol.check_inventory_times(registration)["send_date"]
    checks = []
    for retry in (False, True):
        marker = _cache(retry) / "outcome.json"
        if marker.exists():
            current = protocol._read_record(marker)
            protocol.check_collection(registration, current["checked_at"])
        else:
            when = acquire.stamp()
            start = protocol.WINDOW["last_index_if_needed" if retry else "first_index_at_or_after"]
            if when[:10] != protocol.WINDOW["primary_date"] or when[11:16] < start:
                raise ValueError(
                    f"Run the registered inventory check on the final date from {start} IST"
                )
            current = _inventory(retry=retry, registration=registration)
            protocol.check_collection(registration, current["checked_at"])
            delivery.write(marker, delivery.pretty(protocol._as_record(current)))
            print("Inventory", current, flush=True)
            if not retry and current["reason"] != "eligible":
                print("Use the later registered check before choosing a date.", flush=True)
                return None
        checks.append(current)
        if current["reason"] == "eligible":
            break
    return protocol.record_window(checks)["send_date"]


def _prepare(stage):
    registration = protocol.verify()
    print("Registered protocol", registration["digest"], flush=True)
    if stage != "training":
        protocol.prerequisites(registration, audit=stage in {"first", "window"})
    if stage != "window":
        for day in STAGES[stage]:
            _prepare_day(day, registration)
        return
    books = Library(allowed_days=FIRST_FINALS)
    if books.days != FIRST_FINALS:
        raise ValueError("Missing either of the first two reserved inputs")
    protocol.check_editions(registration, books, FIRST_FINALS)
    send = window(registration)
    if send == protocol.EARLIER_SEND:
        _prepare_day(final_dates(send)[-1], registration)
    if send:
        print(f"Final puzzle dates for a {send} submission", final_dates(send), flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=(*STAGES, "window"))
    stage = parser.parse_args(argv).stage
    with local.owner(protocol.WORK):
        _prepare(stage)


if __name__ == "__main__":
    main()
