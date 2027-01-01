"""Check forecasts for reaching 5–6 on already chosen boards, without rerunning play."""

from __future__ import annotations

import math
from fractions import Fraction

from creator import policy

_LIMITS = {"sports_fan": 3, "entertainment_fan": 4, "current_affairs_fan": 6}
_LENGTHS = {"training": 5, "audit": 2, "finals": 3}


def _paths(counts, limit):
    """Independently enumerate all eight-bit histories with a common integer denominator."""
    if len(counts) != 8 or not 1 <= limit <= 8:
        raise ValueError("Expected eight chances and a valid stopping rule")
    total = math.prod(a + b for a, b in counts)
    masses, stops = [0] * 9, 0
    for mask in range(256):
        score, streak, weight = 0, 0, 1
        for i, (hits, misses) in enumerate(counts):
            correct = (mask >> i) & 1
            # Unplayed bits still carry mass. The score and miss streak stay put.
            weight *= hits if correct else misses
            if streak < limit:
                score += correct
                streak = 0 if correct else streak + 1
        masses[score] += weight
        if streak == limit:
            stops += weight
    if sum(masses) != total:
        raise ValueError("Forecast lost probability mass")
    return [Fraction(n, total) for n in masses], Fraction(stops, total)


def _checked(forecast, state, slots, limit):
    cells = forecast["cells"]
    rates = policy.rates(state)
    probabilities = {slot: rates[cells[slot]] for slot in slots}
    order = sorted(slots, key=probabilities.get, reverse=True)
    if (
        len(probabilities) != 8
        or set(cells) != set(slots)
        or probabilities != forecast["word_probs"]
        or order != forecast["order"]
    ):
        raise ValueError("Forecast differs from the pre-play estimates or clue order")
    distribution, stop = _paths([state["counts"][cells[slot]] for slot in order], limit)
    target = distribution[5] + distribution[6]
    wanted = [*distribution, stop, target]
    saved = [*forecast["distribution"], forecast["stop_probability"], forecast["in_band_probability"]]
    if any(
        not math.isclose(float(a), b, rel_tol=0, abs_tol=1e-12)
        for a, b in zip(wanted, saved, strict=True)
    ):
        raise ValueError("Saved forecast differs from enumeration of hit and miss patterns")
    return target


def _observations(row):
    choice = row["choice"]
    slots = [word["id"] for word in choice["words"]]
    plays = row["puzzle"]["plays"]
    observations = {}
    for play in plays:
        who = play["persona"]
        if who not in _LIMITS or who in observations:
            raise ValueError("Unexpected or repeated reader")
        initial = choice["frozen_forecast"][who]
        updated = choice["forecast"][who]
        if initial["cells"] != updated["cells"]:
            raise ValueError("Different assignments of clue groups")
        solved, tried = play["words_solved"], len(play["attempts"])
        if (
            type(solved) is not int
            or not 0 <= solved <= tried <= 8
            or solved != row["metrics"]["solved"][who]
        ):
            raise ValueError("Invalid reader result")
        observations[who] = {
            "solved": solved,
            "attempts": tried,
            "outcome": int(solved in (5, 6)),
            "initial": _checked(initial, policy.initial_state(), slots, _LIMITS[who]),
            "updated": _checked(updated, row["state_before"], slots, _LIMITS[who]),
        }
    if observations.keys() != _LIMITS.keys():
        raise ValueError("Missing reader")
    return observations


def _summary(boards):
    rows = [item for readers in boards for item in readers.values()]

    def error(field):
        return sum((r[field] - r["outcome"]) ** 2 for r in rows) / len(rows)

    initial, updated = error("initial"), error("updated")
    return {
        "plays": len(rows),
        "in_band": sum(r["outcome"] for r in rows),
        "all_in_band": sum(all(r["outcome"] for r in readers.values()) for readers in boards),
        "mean_distance": sum(max(0, 5 - r["solved"], r["solved"] - 6) for r in rows) / len(rows),
        "initial_error": float(initial),
        "updated_error": float(updated),
        "delta": float(updated - initial),
    }


def evaluate(report):
    """Score one verified report. Exclude the shared training start and all control boards."""
    kind, rounds = report["kind"], report["rounds"]
    if len(rounds) != _LENGTHS[kind] or report["days"] != [r["date"] for r in rounds]:
        raise ValueError("Unexpected forecast schedule")
    boards, dates = [], []
    state = report["initial_state"]
    if kind == "training":
        if state != policy.initial_state():
            raise ValueError("Unexpected prior")
    elif state != report["frozen_state"] or state["round"] != 5:
        raise ValueError("Expected the frozen training state")
    for position, row in enumerate(rounds, 1):
        if row["state_before"] != state or row["round"] != position:
            raise ValueError("Inconsistent checkpoint or position")
        if kind == "training":
            state = row["state_after"]
            if position == 1:
                continue
        readers = _observations(row)
        boards.append(readers)
        dates.append(
            {
                "date": row["date"],
                "position": position,
                **_summary([readers]),
                "readers": {
                    who: {**r, "initial": float(r["initial"]), "updated": float(r["updated"])}
                    for who, r in readers.items()
                },
            }
        )
    return {**_summary(boards), "dates": dates}
