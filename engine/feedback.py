"""Explain one completed choice using the recorded checkpoints and individual observations.

We never play a proposed alternative or change an earlier selection. Omitting a hit or
miss here only changes a count for the current decision. The other attempts stay fixed.
"""

from __future__ import annotations

from collections import Counter
from copy import deepcopy

from creator import policy
from creator.validation import WORD_COUNT
from news.acquire import canonical
from solver.referee import PERSONAS

from . import history, suite


def _attempts(row, update):
    """Attach each observation to its original clue and one-based reader step."""
    slots = {word["id"]: word for word in row["choice"]["words"]}
    moves = {play["persona"]: play["attempts"] for play in row["puzzle"]["plays"]}
    seen = Counter()
    items = []
    for obs in update["observations"]:
        who = obs["persona"]
        move = moves[who][seen[who]]
        word = slots[obs["word"]]
        seen[who] += 1
        if move["word"] != obs["word"] or (move["guess"] == word["answer"]) != obs["hit"]:
            raise ValueError("Attempt and observation differ")
        items.append(
            {
                **obs,
                "step": seen[who],
                "clue": word["clue"],
                "answer": word["answer"],
                "guess": move["guess"],
            }
        )
    return items


def _states(earlier):
    """Only completed adaptive plays on earlier dates of the same trial enter the counts."""
    state = policy.initial_state()
    yield None, None, state, []
    for row in earlier:
        if canonical(row["state_before"]) != canonical(state):
            raise ValueError("Feedback history does not start from the previous checkpoint")
        state, update = policy.update(state, row["choice"], row["puzzle"]["plays"])
        if canonical((state, update)) != canonical((row["state_after"], row["update"])):
            raise ValueError("Feedback history differs from the recorded learning update")
        yield row["header"]["position"], row["header"]["date"], state, _attempts(row, update)


def _omissions(initial, state, select):
    # Two observations with the same category and outcome affect the selector
    # identically. Count every such attempt, then compute that choice only once.
    for cell in policy.CELLS:
        for index in (0, 1):
            count = state["counts"][cell][index] - initial["counts"][cell][index]
            if not count:
                continue
            reduced = deepcopy(state)
            reduced["counts"][cell][index] -= 1
            reduced_rate = policy.rates(reduced)[cell]
            yield {
                "cell": cell,
                "hit": index == 0,
                "count": count,
                "rate": reduced_rate,
                "pick": select(reduced),
            }


def trace(edition, earlier, target):
    """Replay decisions at the recorded sample. Target outcomes are deliberately unnecessary."""
    chosen, control = target["choice"], target["control"]["choice"]
    selection = chosen["selection"]
    view = target["header"]
    if (
        not 2 <= view["round"] <= suite.ROUNDS
        or len(earlier) != view["round"] - 1
        or any(
            r["header"]["trial"] != view["trial"]
            or r["header"]["position"] != view["position"] - len(earlier) + i
            or r["header"]["round"] != i + 1
            for i, r in enumerate(earlier)
        )
        or view["date"] != edition.manifest["date"]
        or view["choice_id"] != chosen["id"]
        or chosen["manifest_digest"] != edition.manifest["digest"]
    ):
        raise ValueError("Use the original puzzle and its complete previous rounds")

    boards = {}
    initial = policy.initial_state()

    def select(state):
        choice = edition.select(state, seed=selection["seed"], sample_size=selection["sample_size"])
        if choice["sample_digest"] != chosen["sample_digest"]:
            raise ValueError("The layout sample changed between checkpoints")
        if state == initial and canonical(choice) != canonical(control):
            raise ValueError("Initial rates must recover the exact control choice")
        if state == target["state_before"] and canonical(choice) != canonical(chosen):
            raise ValueError("The final checkpoint must recover the original choice")
        key = choice["id"]
        if key not in boards:
            boards[key] = {k: choice[k] for k in ("grid", "words", "layout_id", "crossings")}
        return {
            "id": key,
            "loss": choice["loss"],
            "expected": {
                who: estimate["expected_solved"] for who, estimate in choice["forecast"].items()
            },
        }

    checkpoints = []
    for position, date, state, attempts in _states(earlier):
        checkpoints.append(
            {
                "position": position,
                "date": date,
                "state": state,
                "pick": select(state),
                "skipped": len(PERSONAS) * WORD_COUNT - len(attempts) if position else 0,
                "attempts": attempts,
                "omissions": list(_omissions(initial, state, select)),
            }
        )
    if canonical(checkpoints[-1]["state"]) != canonical(target["state_before"]):
        raise ValueError("The original pre-play state differs from prior feedback")
    return {
        **{k: view[k] for k in ("date", "round", "trial", "position")},
        "sample_digest": chosen["sample_digest"],
        "layout_count": selection["layout_count"],
        "combination_count": selection["combination_count"],
        "boards": boards,
        "checkpoints": checkpoints,
    }


def inspect(library, store, key, position):
    """Recover one contiguous trial without recomputing each preceding prefix separately."""
    run = store.get(key)
    if run["kind"] not in {"suite", "training"} or run["status"] != "completed":
        raise LookupError("Trace only completed training or practice trials")
    config = run["config"]
    if library.identity(config["days"]) != run["identity"]:
        raise ValueError("Open the original revision to trace its feedback")
    trial, current = divmod(position - 1, suite.ROUNDS)
    if not current:
        raise LookupError("The first puzzle uses only the starting rates")
    if trial < 0 or position > run["done"]:
        raise LookupError("Unknown trial")
    practice = run["kind"] == "suite"
    if practice:
        block_count = len(config["blocks"])
        block = trial % block_count
        days = config["blocks"][block]
        offset = suite.search_offset(trial, block_count, config.get("refresh", 0))
    else:
        days = config["days"]

    state = policy.initial_state()
    rows = []
    for step in range(current + 1):
        view, row = store.one(key, trial * suite.ROUNDS + step + 1)
        day = days[step]
        if view["date"] != day or view["trial"] != trial + 1 or view["round"] != step + 1:
            raise ValueError("Feedback history crosses a trial or date boundary")
        edition = library.edition(day, config["budget"])
        if practice:
            # Reconstruct only the archived pair. No alternative is played.
            edition = edition.for_search(offset)
            row = suite._pair(
                edition,
                edition.manifest,
                state,
                trial=trial,
                block_index=block,
                round_number=step + 1,
                seed=config["seed"],
                sample_size=config["sample_size"],
                isolated=False,
                detailed=True,
                offset=offset,
            )
            if history.header(row["record"]) != view:
                raise ValueError("Feedback reconstruction differs from the recorded trial")
        else:
            if not row:
                raise LookupError("Missing training puzzle")
            edition._verify_choice(row["choice"])
        rows.append({"header": view, **row})
        if step < current:
            state = row["state_after"]
    return trace(edition, rows[:-1], rows[-1])
