"""Prepare the registered news editions. This command never selects or plays a puzzle."""

from __future__ import annotations

import argparse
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


def _prepare_day(day, registration):
    if (edition.PACKS / f"{day}.json.gz").is_file():
        pack = edition.load(day)
    else:
        acquire.acquire(_site(), day, archived=True)
        pack = edition.build(day, archived=True)
    protocol.check_collection(registration, pack["retrieved_at"])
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
        send = protocol.send_date()
        protocol.check_inventory_times(registration)
        return send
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
