"""Five observed updates, a frozen comparator, and three sealed held-out puzzles.

The caller provides prepared editions and owns persistence. This module performs
no acquisition, source selection, clock reads or file writes.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from copy import deepcopy
from datetime import date, timedelta

from creator import policy, validation
from news.acquire import canonical
from news.edition import digest
from solver import reader, referee

from . import suite
from .edition import Edition

_FORMAT = 1
_TRAIN_DAYS, _FINAL_DAYS = 5, 3
_PEOPLE = tuple(validation.LIMITS)
_DAY_FIELDS = {"round", "date", "choice", "puzzle", "audits", "metrics", "state_before", "state_after"}
_REPORT_FIELDS = {
    "format",
    "kind",
    "days",
    "manifests",
    "settings",
    "rounds",
    "initial_state",
    "frozen_state",
    "summary",
    "digest",
}


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _same(actual, expected, name):
    # Python considers True == 1 and 1 == 1.0. Their archived values differ.
    _require(canonical(actual) == canonical(expected), f"Inconsistent {name}")


def _day(value):
    _require(isinstance(value, str), "Expected a date in YYYY-MM-DD")
    day = date.fromisoformat(value)
    _require(day.isoformat() == value, "Expected a date in YYYY-MM-DD")
    return day


def _settings(seed, sample_size, isolated, on_event):
    _require(type(seed) is int, "Expected an integer seed")
    _require(
        sample_size is None or (type(sample_size) is int and sample_size > 0), "Invalid sample size"
    )
    _require(type(isolated) is bool, "Expected a boolean isolated flag")
    _require(on_event is None or callable(on_event), "Expected an event callback")
    return {"seed": seed, "sample_size": sample_size, "isolated": isolated}


def _check_digest(record, name):
    value = {k: v for k, v in record.items() if k != "digest"}
    _require(digest(value) == record.get("digest"), f"Invalid {name} digest")


def _prepare(editions, count):
    _require(len(editions) == count, f"Expected {count} editions")
    by_day, manifests = {}, {}
    for edition in editions:
        manifest = edition.manifest
        day = manifest["date"]
        _day(day)
        _require(day not in by_day, "Expected distinct edition dates")
        _check_digest(manifest, "manifest")
        manifests[day] = manifest
        by_day[day] = edition
    days = sorted(by_day)
    return days, {day: manifests[day] for day in days}, [by_day[d] for d in days]


def _check_final_days(training_days, days, send_date):
    send = _day(send_date)
    _require(set(days).isdisjoint(training_days), "Training and final dates overlap")
    _require(all(_day(d) < send for d in [*days, *training_days]), "All editions must precede send_date")
    _require(send - _day(days[-1]) == timedelta(days=1), "Include the day before send_date")


def _context(phase, number, day, puzzle_id):
    return {"phase": phase, "round": number, "date": day, "puzzle_id": puzzle_id}


def _emit(on_event, ctx, event, **payload):
    if on_event is not None:
        on_event(deepcopy({"event": event, **ctx, **payload}))


def _seal(edition, manifest, state, settings, ctx, on_event):
    choice = edition.select(deepcopy(state), seed=settings["seed"], sample_size=settings["sample_size"])
    _check_choice(choice, manifest, state, settings)
    _emit(on_event, ctx, "sealed", choice=choice, state_before=state, manifest_digest=manifest["digest"])
    return choice


def _play(edition, choice, ctx, settings, on_event):
    def attempt(persona, attempt):
        _emit(on_event, ctx, "attempt", persona=persona, attempt=attempt)

    state = choice["selection"]["state"]
    result = edition.play(
        choice,
        puzzle_id=ctx["puzzle_id"],
        isolated=settings["isolated"],
        on_attempt=attempt if on_event is not None else None,
    )
    row = {
        "round": ctx["round"],
        "date": ctx["date"],
        "choice": choice,
        "state_before": deepcopy(state),
        "state_after": deepcopy(state),
        **result,
    }
    # A callback may persist a completed result immediately. Check the trace before
    # either advancing the counts or handing that result to the journal.
    _check_result(row, edition.manifest, settings, state, ctx["round"], ctx["puzzle_id"])
    return row


def _finish(kind, days, manifests, settings, rounds, initial, frozen, **extra):
    report = {
        "format": _FORMAT,
        "kind": kind,
        "days": days,
        "manifests": manifests,
        "settings": settings,
        "rounds": rounds,
        "initial_state": deepcopy(initial),
        "frozen_state": deepcopy(frozen),
        "summary": _summary(kind, rounds),
        **extra,
    }
    report["digest"] = digest(report)
    verify(report)
    return report


def train(
    editions: Sequence[Edition],
    *,
    seed: int = 0,
    sample_size: int | None = None,
    isolated: bool = True,
    on_event=None,
) -> dict:
    """Play five distinct editions in date order. Freeze before selecting any control."""
    settings = _settings(seed, sample_size, isolated, on_event)
    days, manifests, ordered = _prepare(editions, _TRAIN_DAYS)
    initial = policy.initial_state()
    state, rounds = initial, []
    for i, (day, edition) in enumerate(zip(days, ordered, strict=True), 1):
        ctx = _context("training", i, day, f"round-{i}")
        choice = _seal(edition, manifests[day], state, settings, ctx, on_event)
        row = _play(edition, choice, ctx, settings, on_event)
        state, row["update"] = policy.update(state, choice, row["puzzle"]["plays"])
        row["state_after"] = deepcopy(state)
        _check_update(row)
        rounds.append(row)
        _emit(on_event, ctx, "completed", result=row)

    frozen = deepcopy(state)
    _emit(on_event, ctx, "frozen", frozen_state=frozen)
    for row, edition in zip(rounds, ordered, strict=True):
        day, i = row["date"], row["round"]
        ctx = _context("control", i, day, f"control-{i}")
        choice = _seal(edition, manifests[day], initial, settings, ctx, on_event)
        _check_pair(row["choice"], choice, i)
        control = _play(edition, choice, ctx, settings, on_event)
        comparison = policy.compare(
            row["choice"], row["puzzle"]["plays"], choice, control["puzzle"]["plays"]
        )
        row.update(control=control, comparison=comparison)
        _check_comparison(row)
        _emit(on_event, ctx, "completed", result=control, comparison=comparison)
    return _finish("training", days, manifests, settings, rounds, initial, frozen)


def evaluate_one(
    edition: Edition,
    frozen_state: dict,
    *,
    puzzle_id: str,
    seed: int = 0,
    sample_size: int | None = None,
    isolated: bool = True,
    on_event=None,
) -> dict:
    """Evaluate a single fixed checkpoint, without a comparison or an update."""
    settings = _settings(seed, sample_size, isolated, on_event)
    _require(isinstance(puzzle_id, str) and puzzle_id.strip(), "Missing puzzle ID")
    number = 1
    if puzzle_id.startswith("final-"):
        _require(puzzle_id in ("final-1", "final-2", "final-3"), "Invalid final puzzle ID")
        number = int(puzzle_id[-1])
    state = deepcopy(frozen_state)
    policy.rates(state)
    manifest = edition.manifest
    _check_digest(manifest, "manifest")
    _day(manifest["date"])
    ctx = _context("final", number, manifest["date"], puzzle_id)
    choice = _seal(edition, manifest, state, settings, ctx, on_event)
    result = _play(edition, choice, ctx, settings, on_event)
    _emit(on_event, ctx, "completed", result=result)
    return result


def finals(
    training: dict,
    editions: Sequence[Edition],
    *,
    send_date: str,
    on_event=None,
    isolated: bool = True,
) -> dict:
    """Seal all three final decisions before playing the first of the nine sessions."""
    _verify_training(training)
    original = training["settings"]
    settings = _settings(original["seed"], original["sample_size"], isolated, on_event)
    days, manifests, ordered = _prepare(editions, _FINAL_DAYS)
    training_days, training_digest = list(training["days"]), training["digest"]
    _check_final_days(training_days, days, send_date)
    state = deepcopy(training["frozen_state"])
    sealed = {}
    for i, (day, edition) in enumerate(zip(days, ordered, strict=True), 1):
        ctx = _context("final", i, day, f"final-{i}")
        sealed[day] = _seal(edition, manifests[day], state, settings, ctx, on_event)

    def forward(event):
        # evaluate_one reselects immediately before play. Check the whole decision
        # against the original seal and deliver only one seal event per puzzle.
        if event["event"] == "sealed":
            _same(event["choice"], sealed[event["date"]], "precommitted final choice")
        elif on_event is not None:
            on_event(event)

    rounds = [
        evaluate_one(edition, state, puzzle_id=f"final-{i}", on_event=forward, **settings)
        for i, edition in enumerate(ordered, 1)
    ]
    return _finish(
        "finals",
        days,
        manifests,
        settings,
        rounds,
        state,
        state,
        send_date=send_date,
        training_days=training_days,
        training_digest=training_digest,
    )


def _training_text(matched):
    a, c = matched["adaptive"], matched["control"]
    primary = matched["mean_distance_delta"]
    if primary < 0:
        direction = f"Mean distance fell by {-primary:.3f} words."
    elif primary > 0:
        direction = f"Mean distance rose by {primary:.3f} words."
    else:
        direction = "Mean distance was unchanged."
    return (
        f"Over rounds 2–5, the learned choices averaged {a['mean_distance']:.3f} words outside "
        f"the 5–6 target, compared with {c['mean_distance']:.3f} for the initial policy. {direction} "
        f"Of four days, {matched['improved']} improved, {matched['tied']} tied and "
        f"{matched['regressed']} regressed. The choice changed on {matched['changed']} of 4 days. "
        f"On the same {a['attempts']} attempted slots, mean squared prediction error was "
        f"{a['brier']:.4f} with updated rates and {a['frozen_brier']:.4f} with initial rates."
    )


def _training_summary(rounds):
    # Share the rehearsal arithmetic without passing official days through its date guard.
    all_pairs, matched = suite._Pairs(), suite._Pairs()
    readers = {who: suite._Reader() for who in _PEOPLE}
    for row in rounds:
        comparison = row["comparison"]
        all_pairs.add(comparison)
        if row["round"] > 1:
            matched.add(comparison)
        exposure = {
            side: suite._exposure(item["choice"], item["puzzle"]["plays"])
            for side, item in (("adaptive", row), ("control", row["control"]))
        }
        for who, group in readers.items():
            group.add(who, {"round": row["round"], "exposure": exposure, **comparison})
    totals, primary = all_pairs.report(), matched.report()
    plays = totals["adaptive"]["plays"] + totals["control"]["plays"]
    return {
        "pairs": len(rounds),
        "actual_plays": plays,
        "reused_plays": 0,
        "adaptive": totals["adaptive"],
        "control": totals["control"],
        "matched": primary,
        "personas": {who: group.report() for who, group in readers.items()},
        "explanation": _training_text(primary),
    }


def _summary(kind, rounds):
    if kind == "training":
        return _training_summary(rounds)
    totals = suite._Side()
    for row in rounds:
        totals.add(row["metrics"])
    summary = totals.report()
    del summary["brier_delta"], summary["frozen_brier"]
    personas = {}
    for who in _PEOPLE:
        solved = [r["metrics"]["solved"][who] for r in rounds]
        n = len(solved)
        gave_up = sum(p["gave_up"] for r in rounds for p in r["puzzle"]["plays"] if p["persona"] == who)
        unplayed = [r["metrics"]["unplayed"][who] for r in rounds]
        early = sum(count > 0 for count in unplayed)
        in_band = sum(k in (5, 6) for k in solved)
        personas[who] = {
            "plays": n,
            "solved": solved,
            "mean_solved": sum(solved) / n,
            "mean_distance": sum(map(policy.distance, solved)) / n,
            "in_band": in_band,
            "in_band_rate": in_band / n,
            "gave_up": gave_up,
            "give_up_rate": gave_up / n,
            "early_stops": early,
            "early_stop_rate": early / n,
            "skipped": sum(unplayed),
        }
    summary.update(
        actual_plays=summary["plays"],
        personas=personas,
        explanation=(
            f"The frozen creator reached 5–6 solves in {summary['in_band']} of {summary['plays']} plays. "
            f"All three readers reached the target on {summary['all_in_band']} of {len(rounds)} days. "
            f"Mean distance was {summary['mean_distance']:.3f} words."
        ),
    )
    return summary


def _forecast_loss(forecast):
    return policy._objective([forecast[who]["expected_distance"] for who in _PEOPLE])


def _check_choice(choice, manifest, state, settings):
    selection = choice["selection"]
    _same(selection["state"], state, "selection state")
    for key in ("seed", "sample_size"):
        _same(selection[key], settings[key], key)
    available = manifest["pool"]["layout_count"]
    _same(
        selection["layout_count"], min(available, settings["sample_size"] or available), "layout count"
    )
    _same(choice["manifest_digest"], manifest["digest"], "edition manifest")
    for key in ("edition_digest", "pool_digest"):
        _same(choice[key], manifest[key], key)
    _require(re.fullmatch("[0-9a-f]{64}", choice["sample_digest"]), "Invalid sample digest")
    _same(choice["state_digest"], digest(state), "checkpoint digest")
    _same(choice["layout_id"], digest(choice["grid"]), "layout digest")
    _same(choice["id"], policy._choice_id(choice["grid"], choice["words"]), "choice digest")
    articles, answers = set(manifest["article_ids"]), set(manifest["answers"])
    for word in choice["words"]:
        _require(word["article_id"] in articles and word["answer"] in answers, "Choice outside edition")
    forecast = policy._forecast(choice["words"], policy.rates(state))
    baseline = policy._forecast(choice["words"], policy.rates(policy.initial_state()))
    _same(choice["forecast"], forecast, "pre-play forecast")
    _same(choice["frozen_forecast"], baseline, "initial forecast")
    _same(choice["loss"], _forecast_loss(forecast), "forecast loss")


def _check_pair(adaptive, control, number):
    for key in ("manifest_digest", "pool_digest", "sample_digest"):
        _same(control[key], adaptive[key], f"control {key}")
    if number == 1:
        _same(adaptive, control, "round one choices")


def _check_audits(result, manifest):
    puzzle, audits = result["puzzle"], result["audits"]
    _require(set(audits) == set(_PEOPLE), "Incomplete reader audits")
    board = referee.project(puzzle, [], _PEOPLE[0])
    del board["reading"]
    board_hash = digest(board)
    answers = {word["id"]: word["answer"] for word in puzzle["words"]}
    for play in puzzle["plays"]:
        who = play["persona"]
        audit = audits[who]
        _same(audit["board_hash"], board_hash, "masked board")
        _require(re.fullmatch("[0-9a-f]{64}", audit["view_hash"]), "Invalid reader view digest")
        _same(
            audit["evidence_counts"],
            {
                "headlines": len(manifest["article_ids"]),
                "full_articles": manifest["counts"][who.removesuffix("_fan")],
            },
            "reader access",
        )
        untried = {slot["id"]: reader.cells(slot) for slot in board["slots"]}
        confirmed, streak = {}, 0
        for trace, attempt in zip(audit["attempts"], play["attempts"], strict=True):
            move = {k: v for k, v in trace.items() if k not in ("hit", "streak")}
            positions = referee._check_move(move, untried, confirmed)
            _same(attempt, {"word": move["word"], "guess": move["guess"]}, "committed attempt")
            del untried[move["word"]]
            hit = move["guess"] == answers[move["word"]]
            streak = 0 if hit else streak + 1
            if hit:
                confirmed.update(zip(positions, move["guess"], strict=True))
            _same([trace["hit"], trace["streak"]], [hit, streak], "attempt result")


def _check_result(row, manifest, settings, state, number, puzzle_id, *, learning=False):
    expected_keys = _DAY_FIELDS | {"update", "comparison", "control"} if learning else _DAY_FIELDS
    _require(set(row) == expected_keys, "Unexpected round fields")
    puzzle, choice = row["puzzle"], row["choice"]
    day = manifest["date"]
    _same(
        [row["round"], row["date"], puzzle["news_date"], puzzle["puzzle_id"]],
        [number, day, day, puzzle_id],
        "round identity",
    )
    _same(row["state_before"], state, "incoming checkpoint")
    if not learning:
        _same(row["state_after"], state, "unchanged checkpoint")
    _check_choice(choice, manifest, state, settings)
    validation.validate(puzzle, final=puzzle_id.startswith("final-"))
    _require(
        set(puzzle) == {"puzzle_id", "news_date", "grid", "words", "plays"}, "Unexpected puzzle fields"
    )
    _same(puzzle["grid"], choice["grid"], "played grid")
    for word, slot in zip(puzzle["words"], choice["words"], strict=True):
        _require(set(word["source"]) == {"title", "url", "published_date"}, "Unexpected source fields")
        _same(
            {k: v for k, v in word.items() if k != "source"},
            {k: slot[k] for k in ("id", "direction", "row", "col", "answer", "clue", "topic")},
            "played word",
        )
    _check_audits(row, manifest)
    _same(row["metrics"], policy.metrics(choice, puzzle["plays"]), "round metrics")


def _check_update(row):
    # Reconstruct counts from the attempts without executing another learning step.
    before, after, update = row["state_before"], row["state_after"], row["update"]
    observed = policy._observations(row["choice"], row["puzzle"]["plays"])
    delta = {cell: [0, 0] for cell in policy.CELLS}
    for item in observed:
        delta[item["cell"]][0 if item["hit"] else 1] += 1
    expected = deepcopy(before)
    expected["round"] += 1
    for cell, pair in delta.items():
        for i, added in enumerate(pair):
            expected["counts"][cell][i] += added
    _same(after, expected, "learned counts")
    _same(update["round"], expected["round"], "update number")
    _same(update["observations"], observed, "observed labels")
    _same(update["delta"], delta, "count increments")
    old, new = policy.rates(before), policy.rates(after)
    _same(update["rates_before"], old, "old rates")
    _same(update["rates_after"], new, "new rates")
    _same(update["explanation"], policy.explain_update(old, new, delta), "update explanation")


def _check_comparison(row):
    control = row["control"]
    a, c = row["choice"], control["choice"]
    _check_pair(a, c, row["round"])
    if a["id"] == c["id"]:
        _same(row["puzzle"]["plays"], control["puzzle"]["plays"], "deterministic plays")
        _same(row["audits"], control["audits"], "deterministic audits")
    left, right = row["metrics"], control["metrics"]
    chosen = {w["answer"]: w["clue"] for w in a["words"]}
    fixed = {w["answer"]: w["clue"] for w in c["words"]}
    _same(
        row["comparison"],
        {
            "adaptive": left,
            "control": right,
            "changed": a["id"] != c["id"],
            "layout_changed": a["layout_id"] != c["layout_id"],
            "answers_added": sorted(chosen.keys() - fixed.keys()),
            "answers_removed": sorted(fixed.keys() - chosen.keys()),
            "clues_changed": sorted(k for k in chosen.keys() & fixed.keys() if chosen[k] != fixed[k]),
            "mean_distance_delta": left["mean_distance"] - right["mean_distance"],
            "brier_delta": left["brier"] - left["frozen_brier"],
        },
        "paired comparison",
    )


def _check_days(days, count):
    _require(
        isinstance(days, list) and len(days) == count and sorted(set(days)) == days,
        "Invalid report dates",
    )
    for day in days:
        _day(day)


def verify(report: dict) -> bool:
    """Check the content digest and internal replay invariants without loading any news."""
    try:
        _check_digest(report, "report")
        json.dumps(report, allow_nan=False)
        _same(report["format"], _FORMAT, "report format")
        kind, days, rounds = report["kind"], report["days"], report["rounds"]
        _require(kind in ("training", "finals"), "Unknown report kind")
        training = kind == "training"
        extra = set() if training else {"send_date", "training_days", "training_digest"}
        _require(set(report) == _REPORT_FIELDS | extra, "Unexpected formal report fields")
        _check_days(days, _TRAIN_DAYS if training else _FINAL_DAYS)
        _require(set(report["manifests"]) == set(days), "Invalid manifest dates")
        settings = report["settings"]
        _same(
            settings,
            _settings(settings["seed"], settings["sample_size"], settings["isolated"], None),
            "settings",
        )
        initial = report["initial_state"]
        policy.rates(initial)
        if training:
            _same(initial, policy.initial_state(), "initial policy")
        else:
            _require(initial["round"] == _TRAIN_DAYS, "Expected a fifth-round final checkpoint")
            _require(re.fullmatch("[0-9a-f]{64}", report["training_digest"]), "Invalid training digest")
            _check_days(report["training_days"], _TRAIN_DAYS)
            _check_final_days(report["training_days"], days, report["send_date"])
        state = initial
        for i, (day, row) in enumerate(zip(days, rounds, strict=True), 1):
            manifest = report["manifests"][day]
            _check_digest(manifest, "manifest")
            _same(manifest["date"], day, "manifest date")
            puzzle_id = f"round-{i}" if training else f"final-{i}"
            _check_result(row, manifest, settings, state, i, puzzle_id, learning=training)
            if training:
                _check_update(row)
                _check_result(row["control"], manifest, settings, initial, i, f"control-{i}")
                _check_comparison(row)
                state = row["state_after"]
        _same(report["frozen_state"], state, "frozen state")
        _same(report["summary"], _summary(kind, rounds), "report summary")
    except (AttributeError, TypeError, KeyError, IndexError, OverflowError) as exc:
        raise ValueError("Malformed formal report") from exc
    return True


def _verify_training(training):
    verify(training)
    _require(training["kind"] == "training", "Expected a training report")


def _selection_text(row):
    pair = row["comparison"]
    if row["round"] == 1:
        return "Both creators started from the same counts and chose the same puzzle."
    if not pair["changed"]:
        return "The updated counts left the choice unchanged."
    changes = []
    if pair["layout_changed"]:
        changes.append("a different grid")
    if pair["clues_changed"]:
        label = "a new clue" if len(pair["clues_changed"]) == 1 else "new clues"
        changes.append(label + " for " + ", ".join(pair["clues_changed"]))
    what = " and ".join(changes) or "a different clue variant"
    fixed = row["control"]["choice"]
    forecast = policy._forecast(fixed["words"], policy.rates(row["state_before"]))
    return (
        f"The learned policy chose {what}. With the updated rates, forecast loss was "
        f"{row['choice']['loss']:.3f} for this choice and {_forecast_loss(forecast):.3f} for the control board."
    )


def improvement_log(training: dict) -> str:
    """Generate exactly five entries, including the last update and the measured comparison."""
    _verify_training(training)
    paragraphs = [
        training["summary"]["explanation"],
        "Scores are out of eight in sports, entertainment and current affairs order. "
        "The control used the initial rates on the same daily options. Lower loss is better.",
    ]
    for row in training["rounds"]:
        a, c = row["metrics"], row["control"]["metrics"]
        adaptive = ", ".join(str(a["solved"][who]) for who in _PEOPLE)
        control = ", ".join(str(c["solved"][who]) for who in _PEOPLE)
        paragraphs.append(f"## Round {row['round']} · {row['date']}")
        paragraphs.append(
            f"Readers scored **{adaptive}**. The control scored **{control}**. "
            f"Mean distance was {a['mean_distance']:.2f} versus {c['mean_distance']:.2f}. "
            f"{_selection_text(row)}"
        )
        explanation = row["update"]["explanation"]
        if row["round"] == _TRAIN_DAYS:
            explanation += " The fifth update froze these counts for all three final puzzles."
        paragraphs.append(explanation)
    return "\n\n".join(paragraphs) + "\n"
