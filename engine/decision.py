"""Explain a completed training choice by switching groups of earlier observations.

This is a post-run view. It has no submission, play or journal-writing path.
Every hypothetical choice uses the actual sample and the same ranking function.
"""

from __future__ import annotations

from creator import policy
from news.acquire import canonical

from . import jobs, rate_scores, suite


def switches(edition, before, *, seed, sample_size):
    """Choose under every subset of the five rates, using only earlier observations."""
    initial = policy.initial_state()
    policy.rates(before)
    if not 1 <= before["round"] < 5:
        raise ValueError("Rate comparisons require one to four earlier updates")
    choices = []
    for mask in range(1 << len(policy.CELLS)):
        state = {
            "round": before["round"] if mask else 0,
            "counts": {
                name: (before if mask & (1 << i) else initial)["counts"][name]
                for i, name in enumerate(policy.CELLS)
            },
        }
        result = edition.select(state, seed=seed, sample_size=sample_size)
        if choices and result["sample_digest"] != choices[0]["sample_digest"]:
            raise ValueError("Changed layout sample in decision comparison")
        choices.append(result)
    return choices


def alternatives(edition, row):
    """Try each subset of the five observed rates. Never use this puzzle's own plays."""
    before = row["state_before"]
    initial = policy.initial_state()
    chosen = row["choice"]
    fixed = row["control"]["choice"]
    original, learned = policy.rates(initial), policy.rates(before)
    selection = chosen["selection"]
    if (
        before["round"] < 1
        or before["round"] >= 5
        or canonical(before) != canonical(selection["state"])
        or chosen["sample_digest"] != fixed["sample_digest"]
        or chosen["manifest_digest"] != edition.manifest["digest"]
    ):
        raise ValueError("A matching pair and an earlier training update are required")
    groups, enabled = [], 0
    for i, name in enumerate(policy.CELLS):
        hits, misses = (
            n - n0 for n, n0 in zip(before["counts"][name], initial["counts"][name], strict=True)
        )
        if min(hits, misses) < 0:
            raise ValueError("Prior counts went backwards")
        if original[name] != learned[name]:
            enabled |= 1 << i
        groups.append(
            {
                "key": name,
                "initial": original[name],
                "used": learned[name],
                "hits": hits,
                "misses": misses,
            }
        )
    full = (1 << len(groups)) - 1
    picks, boards = [], {}
    choices = switches(edition, before, seed=selection["seed"], sample_size=selection["sample_size"])
    for mask, result in enumerate(choices):
        if result["sample_digest"] != chosen["sample_digest"]:
            raise ValueError("Changed layout sample in decision comparison")
        if mask in (0, full) and canonical(result) != canonical(chosen if mask else fixed):
            raise ValueError("Could not reconstruct both saved choices")
        identity = result["id"]
        if identity not in boards:
            boards[identity] = {key: result[key] for key in ("grid", "words", "layout_id", "crossings")}
        picks.append(
            {
                "id": identity,
                "loss": result["loss"],
                "expected": {person: f["expected_solved"] for person, f in result["forecast"].items()},
            }
        )
    subsets = [
        mask for mask, pick in enumerate(picks) if pick["id"] == chosen["id"] and not (mask & ~enabled)
    ]
    shortest = min(mask.bit_count() for mask in subsets)
    return {
        "date": row["date"],
        "round": row["round"],
        "sample_digest": chosen["sample_digest"],
        "layout_count": selection["layout_count"],
        "combination_count": selection["combination_count"],
        "groups": groups,
        "enabled": enabled,
        "boards": boards,
        "picks": picks,
        "smallest": [mask for mask in subsets if mask.bit_count() == shortest],
    }


def inspect(library, store, key, position):
    run = store.get(key)
    if run["kind"] not in {"suite", "training"} or run["status"] != "completed":
        raise LookupError("Explore only completed training rounds or practice trials")
    config = run["config"]
    if library.identity(config["days"]) != run["identity"]:
        raise ValueError("Open this run at its recorded revision")
    row = jobs.resolve(library, store, key, position)
    if row["round"] == 1:
        raise LookupError("The first puzzle uses only the starting rates")
    edition = library.edition(row["date"], budget=config["budget"])
    if run["kind"] == "suite":
        trial = row["header"]["trial"] - 1
        offset = suite.search_offset(trial, len(config["blocks"]), config.get("refresh", 0))
        edition = edition.for_search(offset)
    result = alternatives(edition, row)
    if scores := rate_scores.lookup(library, run, row["header"], result["picks"]):
        result["measured"] = scores
    return result
