"""Streaming, reproducible five-day development rehearsals with matched controls.

This module receives already prepared editions. It never opens a news file, reads
future results, writes a model checkpoint or runs a formal training or final day.
"""

from __future__ import annotations

import hashlib
import math
from bisect import bisect_left, insort
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from copy import deepcopy
from datetime import date, timedelta
from typing import TYPE_CHECKING

from creator import policy
from creator.validation import LIMITS, TOPICS, WORD_COUNT

if TYPE_CHECKING:
    from .edition import Edition

DEVELOPMENT_WINDOW = (date(2026, 12, 11), date(2026, 12, 20))
ROUNDS = 5
DEFAULT_REFRESH = 25
_SIDES = ("adaptive", "control")
_READERS = tuple(LIMITS)
_N = len(_READERS)


def _integer(value, name, minimum=None):
    if type(value) is not int or (minimum is not None and value < minimum):
        raise ValueError(f"Invalid {name}")


def _day(value: str) -> date:
    if not isinstance(value, str):
        raise ValueError("Expected an ISO development date")
    day = date.fromisoformat(value)
    first, last = DEVELOPMENT_WINDOW
    if day.isoformat() != value or not first <= day <= last:
        raise ValueError(f"{value} falls outside the development window")
    return day


def _validate_block(block: Sequence[Edition]) -> list[dict]:
    if len(block) != ROUNDS:
        raise ValueError("A block requires five editions")
    manifests = [edition.manifest for edition in block]
    days = [_day(item["date"]) for item in manifests]
    if any(day != days[0] + timedelta(days=i) for i, day in enumerate(days)):
        raise ValueError("Each block must use five consecutive distinct days, earliest first")
    return manifests


def _selection_seed(seed: int, trial: int, round_number: int) -> int:
    # Keep the whole seed exact after a trip through a browser's JSON parser.
    material = f"john-suite-v1:{seed}:{trial}:{round_number}".encode()
    return int(hashlib.sha256(material).hexdigest()[:13], 16)


def search_offset(trial: int, blocks: int, refresh: int) -> int:
    """Number of completed construction cycles, independent of any scores."""
    _integer(trial, "trial", 0)
    _integer(blocks, "block count", 1)
    _integer(refresh, "refresh", 0)
    return trial // (refresh * blocks) if refresh else 0


def _exposure(choice: dict, plays: list[dict]) -> dict:
    words = choice["words"]
    return {
        "answers": [word["answer"] for word in words],
        "article_ids": [word["article_id"] for word in words],
        "topics": dict(Counter(word["topic"] for word in words)),
        "direct": sum(word["cue"] == "direct" for word in words),
        "stopped": [play["persona"] for play in plays if play["gave_up"]],
        "stop_probabilities": {
            who: estimate["stop_probability"] for who, estimate in choice["forecast"].items()
        },
    }


def _pair(
    edition: Edition,
    manifest: dict,
    state: dict,
    *,
    trial: int,
    block_index: int | None,
    round_number: int,
    seed: int,
    sample_size: int,
    isolated: bool,
    detailed: bool,
    offset: int,
) -> dict:
    """Seal both choices before any play, then advance from the adaptive trace alone."""
    selection_seed = _selection_seed(seed, trial, round_number)
    choice = edition.select(state, seed=selection_seed, sample_size=sample_size)
    frozen = edition.select(policy.initial_state(), seed=selection_seed, sample_size=sample_size)
    if (
        choice["manifest_digest"] != manifest["digest"]
        or frozen["manifest_digest"] != manifest["digest"]
    ):
        raise ValueError("Edition changed during a rehearsal")
    if (
        choice["sample_digest"] != frozen["sample_digest"]
        or choice["pool_digest"] != frozen["pool_digest"]
        or choice["pool_digest"] != manifest["pool_digest"]
    ):
        raise ValueError("Adaptive and frozen choices require the same layout sample")
    same = choice["id"] == frozen["id"]
    if round_number == 1 and not same:
        raise ValueError("Day one must start from identical counts and decisions")

    label = f"practice-{trial + 1}-{round_number}"
    adaptive = edition.play(choice, puzzle_id=label, isolated=isolated)
    plays = adaptive["puzzle"]["plays"]
    after, update = policy.update(state, choice, plays)
    if same:
        # A deterministic player receives identical input. Score those same
        # attempts under both forecasts, without counting three extra executions.
        control = adaptive
    else:
        control = edition.play(frozen, puzzle_id=f"{label}-control", isolated=isolated)
    control_plays = control["puzzle"]["plays"]
    comparison = policy.compare(choice, plays, frozen, control_plays)
    selection = choice["selection"]
    record = {
        "index": trial,
        "block": block_index,
        "round": round_number,
        "date": manifest["date"],
        "seed": seed,
        "selection_seed": selection_seed,
        "sample_size": sample_size,
        "layout_count": selection["layout_count"],
        "combination_count": selection["combination_count"],
        "search": {
            "offset": offset,
            "seed": manifest["layout_seed"],
            "edition_digest": manifest["edition_digest"],
            "bank_digest": manifest["bank_digest"],
            "budget": manifest["budget"],
            "layouts": manifest["pool"]["layout_count"],
            "combinations": manifest["pool"]["combination_count"],
            "nodes": manifest.get("fallback", {}).get("total_nodes", manifest["layout"]["nodes"]),
        },
        "manifest_digest": manifest["digest"],
        "pool_digest": choice["pool_digest"],
        "sample_digest": choice["sample_digest"],
        "choice_id": choice["id"],
        "control_id": frozen["id"],
        "actual_plays": _N if same else 2 * _N,
        "state_before": state,
        "state_after": after,
        "explanation": update["explanation"],
        "exposure": {"adaptive": _exposure(choice, plays), "control": _exposure(frozen, control_plays)},
        **comparison,
    }
    if reuse := manifest.get("reuse"):
        record["search"]["reused_seed"] = reuse["source_seed"]
        record["search"]["nodes"] = reuse["failure"]["total_nodes"]
    if not detailed:
        return record
    if same:
        control = deepcopy(adaptive)
        control["puzzle"]["puzzle_id"] = f"{label}-control"
    return {
        "choice": choice,
        **adaptive,
        "metrics": comparison["adaptive"],
        "control": {"choice": frozen, **control, "metrics": comparison["control"]},
        "update": update,
        "state_before": state,
        "state_after": after,
        "record": record,
    }


def reconstruct(
    block: Sequence[Edition],
    *,
    trial: int,
    round_number: int,
    seed: int,
    sample_size: int,
    isolated: bool = False,
    block_index: int | None = None,
    offset: int = 0,
) -> dict:
    """Replay just the prefix needed to recover one exact puzzle, control and audit."""
    _integer(trial, "trial", 0)
    _integer(round_number, "round number", 1)
    _integer(seed, "seed")
    _integer(sample_size, "sample size", 1)
    if block_index is not None:
        _integer(block_index, "block index", 0)
    if round_number > ROUNDS or type(isolated) is not bool:
        raise ValueError("Invalid replay round or isolation flag")
    _integer(offset, "search offset", 0)
    _validate_block(block)
    state = policy.initial_state()
    for step in range(1, round_number + 1):
        edition = block[step - 1].for_search(offset)
        result = _pair(
            edition,
            edition.manifest,
            state,
            trial=trial,
            block_index=block_index,
            round_number=step,
            seed=seed,
            sample_size=sample_size,
            isolated=isolated,
            detailed=step == round_number,
            offset=offset,
        )
        state = result["state_after"]
    result["search_manifest"] = edition.manifest
    return result


def run(
    blocks: Sequence[Sequence[Edition]],
    *,
    trials: int,
    seed: int = 0,
    sample_size: int = 16,
    start: int = 0,
    refresh: int = DEFAULT_REFRESH,
    on_pair: Callable[[dict], None] | None = None,
) -> dict:
    """Execute absolute indices [start, trials). Callback exceptions abort immediately."""
    if on_pair is not None and not callable(on_pair):
        raise ValueError("on_pair must be callable")
    report = SuiteSummary()
    for row in iter_pairs(
        blocks, trials=trials, seed=seed, sample_size=sample_size, start=start, refresh=refresh
    ):
        report.add(row)
        if on_pair is not None:
            on_pair(row)
    return report.report()


def iter_pairs(
    blocks: Sequence[Sequence[Edition]],
    *,
    trials: int,
    seed: int = 0,
    sample_size: int = 16,
    start: int = 0,
    refresh: int = DEFAULT_REFRESH,
) -> Iterable[dict]:
    """Yield independent records to a live journal without a second set of counters."""
    _integer(trials, "trials", 1)
    _integer(start, "start", 0)
    _integer(refresh, "refresh", 0)
    _integer(seed, "seed")
    _integer(sample_size, "sample size", 1)
    if not blocks or start > trials:
        raise ValueError("Expected blocks and a start no greater than the trial count")
    metadata = [_validate_block(block) for block in blocks]

    def records():
        prepared = {}
        for trial in range(start, trials):
            index = trial % len(blocks)
            generation = search_offset(trial, len(blocks), refresh)
            state = policy.initial_state()
            for step, base in enumerate(blocks[index]):
                if not generation:
                    edition, manifest = base, metadata[index][step]
                else:
                    # Hold one generation per date. A simultaneous replay of an
                    # older puzzle must not evict the worker's current search.
                    current = prepared.get((index, step))
                    if current is None or current[0] != generation:
                        edition = base.for_search(generation)
                        current = prepared[index, step] = generation, edition, edition.manifest
                    _, edition, manifest = current
                record = _pair(
                    edition,
                    manifest,
                    state,
                    trial=trial,
                    block_index=index,
                    round_number=step + 1,
                    seed=seed,
                    sample_size=sample_size,
                    isolated=False,
                    detailed=False,
                    offset=generation,
                )
                # A consumer storing or decorating a row cannot alter later decisions.
                state = deepcopy(record["state_after"])
                yield record

    return records()


def _ratio(total, denominator):
    return total / denominator if denominator else None


def _histogram(counts):
    return [counts[k] for k in range(WORD_COUNT + 1)]


class _Side:
    def __init__(self):
        self.totals = Counter()
        self.solved = Counter()

    def add(self, scores):
        totals = self.totals
        self.solved.update(scores["solved"].values())
        totals["days"] += 1
        totals["distance"] += sum(scores["distances"].values())
        totals["maximum"] = max(totals["maximum"], scores["worst_distance"])
        totals["all_in_band"] += scores["in_band"] == _N
        for field in (
            "attempts",
            "skipped",
            "blanks",
            "in_band",
            "gave_up",
            "early_stops",
            "worst_distance",
            "order_reversals",
            "order_pairs",
        ):
            totals[field] += scores[field]
        for key in ("brier", "frozen_brier"):
            totals[key] += scores[key] * scores["attempts"]

    def report(self):
        t = self.totals
        days = t["days"]
        plays = days * _N
        return {
            "days": days,
            "plays": plays,
            "mean_solved": _ratio(sum(k * n for k, n in self.solved.items()), plays),
            "solved_histogram": _histogram(self.solved),
            "mean_distance": _ratio(t["distance"], plays),
            "worst_distance": t["maximum"] if days else None,
            "mean_worst_distance": _ratio(t["worst_distance"], days),
            "loss": _ratio(t["distance"] + 0.5 * t["worst_distance"] * _N, plays),
            "in_band": t["in_band"],
            "in_band_rate": _ratio(t["in_band"], plays),
            "all_in_band": t["all_in_band"],
            "all_in_band_rate": _ratio(t["all_in_band"], days),
            "gave_up": t["gave_up"],
            "give_up_rate": _ratio(t["gave_up"], plays),
            "early_stops": t["early_stops"],
            "early_stop_rate": _ratio(t["early_stops"], plays),
            "attempts": t["attempts"],
            "blanks": t["blanks"],
            "skipped": t["skipped"],
            "brier": _ratio(t["brier"], t["attempts"]),
            "frozen_brier": _ratio(t["frozen_brier"], t["attempts"]),
            "brier_delta": _ratio(t["brier"] - t["frozen_brier"], t["attempts"]),
            "order_reversal_rate": _ratio(t["order_reversals"], t["order_pairs"]),
        }


class _Pairs:
    """Keep signed distance changes as exact integer totals across the three readers."""

    def __init__(self):
        self.sides = {key: _Side() for key in _SIDES}
        self.deltas = Counter()
        self.changed = self.layout_changed = 0

    def add(self, row):
        for key in _SIDES:
            self.sides[key].add(row[key])
        adaptive, control = (sum(row[key]["distances"].values()) for key in _SIDES)
        self.deltas[adaptive - control] += 1
        self.changed += row["changed"]
        self.layout_changed += row["layout_changed"]

    def report(self):
        reports = {key: side.report() for key, side in self.sides.items()}
        count = self.deltas.total()
        better = sum(n for k, n in self.deltas.items() if k < 0)
        worse = sum(n for k, n in self.deltas.items() if k > 0)
        gain = sum(-k * n for k, n in self.deltas.items() if k < 0)
        cost = sum(k * n for k, n in self.deltas.items() if k > 0)
        return {
            "pairs": count,
            "changed": self.changed,
            "layout_changed": self.layout_changed,
            "improved": better,
            "regressed": worse,
            "tied": self.deltas[0],
            "mean_distance_delta": _ratio(cost - gain, count * _N),
            "mean_absolute_delta": _ratio(gain + cost, count * _N),
            "mean_improvement": _ratio(gain, better * _N),
            "mean_regression": _ratio(cost, worse * _N),
            "delta_histogram": [{"delta": k / _N, "pairs": n} for k, n in sorted(self.deltas.items())],
            "brier_delta": reports["adaptive"]["brier_delta"],
            **reports,
        }


class _Reader:
    def __init__(self):
        self.histogram = {key: Counter() for key in _SIDES}
        self.stops = Counter()
        self.early = Counter()
        self.skipped = Counter()
        self.stop_mass = Counter()
        self.delta = Counter()

    def add(self, who, row):
        for side in _SIDES:
            self.histogram[side][row[side]["solved"][who]] += 1
            exposure = row["exposure"][side]
            self.stops[side] += who in exposure["stopped"]
            unplayed = row[side]["unplayed"][who]
            self.early[side] += unplayed > 0
            self.skipped[side] += unplayed
            self.stop_mass[side] += exposure["stop_probabilities"][who]
        if row["round"] > 1:
            self.delta[row["adaptive"]["distances"][who] - row["control"]["distances"][who]] += 1

    def report(self):
        result = {}
        for side in _SIDES:
            dist = self.histogram[side]
            n = dist.total()
            result[side] = {
                "plays": n,
                "solved_histogram": _histogram(dist),
                "mean_solved": _ratio(sum(k * count for k, count in dist.items()), n),
                "mean_distance": _ratio(sum(policy.distance(k) * count for k, count in dist.items()), n),
                "in_band": dist[5] + dist[6],
                "in_band_rate": _ratio(dist[5] + dist[6], n),
                "gave_up": self.stops[side],
                "give_up_rate": _ratio(self.stops[side], n),
                "early_stops": self.early[side],
                "early_stop_rate": _ratio(self.early[side], n),
                "skipped": self.skipped[side],
                "mean_stop_probability": _ratio(self.stop_mass[side], n),
            }
        result["matched"] = {
            "pairs": self.delta.total(),
            "improved": sum(n for k, n in self.delta.items() if k < 0),
            "regressed": sum(n for k, n in self.delta.items() if k > 0),
            "tied": self.delta[0],
            "mean_distance_delta": _ratio(sum(k * n for k, n in self.delta.items()), self.delta.total()),
        }
        return result


class _Frequencies:
    """Maintain the same stable top ten as Counter.most_common(10) without rescanning."""

    def __init__(self):
        self.counts = {}
        self.top = []

    def add(self, key):
        old, order = self.counts.get(key, (0, len(self.counts)))
        self.counts[key] = old + 1, order
        item = -(old + 1), order, key
        if len(self.top) == 10 and item > self.top[-1]:
            return
        # The first-seen ordinal breaks ties, even for mixed integer and text IDs.
        if old:
            prior = -old, order, key
            i = bisect_left(self.top, prior)
            if i < len(self.top) and self.top[i] == prior:
                self.top.pop(i)
        insort(self.top, item)
        del self.top[10:]

    def leaders(self):
        return ((key, -negative) for negative, _, key in self.top)


class _Exposure:
    """Cardinality is bounded by the prepared bank and eligible puzzles."""

    def __init__(self):
        self.ids = _Frequencies()
        self.articles = _Frequencies()
        self.answers = _Frequencies()
        self.topics = Counter()
        self.direct = self.days = 0

    def add(self, day, choice_id, exposure):
        self.days += 1
        self.ids.add((day, choice_id))
        for key in exposure["article_ids"]:
            self.articles.add((day, key))
        for answer in exposure["answers"]:
            self.answers.add(answer)
        self.topics.update(exposure["topics"])
        self.direct += exposure["direct"]

    def report(self):
        return {
            "unique_puzzles": len(self.ids.counts),
            "repeated_puzzles": self.days - len(self.ids.counts),
            "unique_answers": len(self.answers.counts),
            "unique_articles": len(self.articles.counts),
            "topics": dict(self.topics),
            "direct": self.direct,
            "indirect": self.days * WORD_COUNT - self.direct,
            "top_puzzles": [
                {"date": day, "id": key, "count": n} for (day, key), n in self.ids.leaders()
            ],
            "top_answers": [{"answer": key, "count": n} for key, n in self.answers.leaders()],
            "top_articles": [
                {"date": day, "article_id": key, "count": n} for (day, key), n in self.articles.leaders()
            ],
        }


class _Calibration:
    """Ten fixed probability bins on exactly the adaptive board's attempted slots."""

    def __init__(self):
        self.bins = [Counter() for _ in range(10)]
        self.cells = {cell: Counter() for cell in policy.CELLS}

    def add(self, name, probability, hits, n):
        if not n:
            return
        for bucket in (self.bins[min(9, int(probability * 10))], self.cells[name]):
            bucket["attempts"] += n
            bucket["hits"] += hits
            bucket["mass"] += n * probability
            bucket["squared_error"] += hits * (1 - probability) ** 2 + (n - hits) * probability**2

    @staticmethod
    def _row(bucket):
        n = bucket["attempts"]
        return {
            "attempts": n,
            "hits": bucket["hits"],
            "mean_probability": _ratio(bucket["mass"], n),
            "hit_rate": _ratio(bucket["hits"], n),
            "brier": _ratio(bucket["squared_error"], n),
        }

    def report(self):
        n = sum(b["attempts"] for b in self.bins)
        return {
            "attempts": n,
            "brier": _ratio(math.fsum(b["squared_error"] for b in self.bins), n),
            "expected_calibration_error": _ratio(
                math.fsum(abs(b["mass"] - b["hits"]) for b in self.bins), n
            ),
            "bins": [
                {"lower": i / 10, "upper": (i + 1) / 10, **self._row(b)} for i, b in enumerate(self.bins)
            ],
            "cells": {name: self._row(b) for name, b in self.cells.items()},
        }


def _validate_scores(scores, exposure):
    solved = scores["solved"]
    if solved.keys() != LIMITS.keys() or any(
        type(v) is not int or not 0 <= v <= WORD_COUNT for v in solved.values()
    ):
        raise ValueError("Invalid persona scores")
    distances = {who: policy.distance(v) for who, v in solved.items()}
    mean = sum(distances.values()) / _N
    worst = max(distances.values())
    if (
        scores["distances"] != distances
        or any(type(v) is not int for v in scores["distances"].values())
        or scores["mean_distance"] != mean
        or scores["worst_distance"] != worst
        or scores["loss"] != mean + 0.5 * worst
        or scores["in_band"] != sum(v == 0 for v in distances.values())
    ):
        raise ValueError("Inconsistent target distances")
    for key in (
        "attempts",
        "skipped",
        "gave_up",
        "early_stops",
        "blanks",
        "order_pairs",
        "order_reversals",
        "in_band",
        "worst_distance",
    ):
        _integer(scores[key], key, 0)
    stopped = exposure["stopped"]
    if (
        len(stopped) != scores["gave_up"]
        or len(set(stopped)) != len(stopped)
        or not set(stopped) <= LIMITS.keys()
        or scores["attempts"] + scores["skipped"] != WORD_COUNT * _N
        or scores["attempts"] < sum(solved.values()) + scores["blanks"]
        or not scores["order_reversals"] <= scores["order_pairs"] <= _N * math.comb(WORD_COUNT, 2)
    ):
        raise ValueError("Inconsistent attempts, stops or skips")
    # Each stopped reader attempted at least all their hits plus their terminal streak.
    unplayed = scores["unplayed"]
    if (
        unplayed.keys() != LIMITS.keys()
        or any(type(n) is not int or n < 0 for n in unplayed.values())
        or sum(unplayed.values()) != scores["skipped"]
        or sum(n > 0 for n in unplayed.values()) != scores["early_stops"]
        or any(
            n > (WORD_COUNT - solved[who] - LIMITS[who] if who in stopped else 0)
            for who, n in unplayed.items()
        )
    ):
        raise ValueError("Inconsistent skipped slots for these scores and stops")
    stops = exposure["stop_probabilities"]
    probabilities = [scores["brier"], scores["frozen_brier"], *stops.values()]
    if stops.keys() != LIMITS.keys() or any(
        type(p) not in (float, int) or not 0 <= p <= 1 for p in probabilities
    ):
        raise ValueError("Invalid forecast scores")
    topics = exposure["topics"]
    answers, articles = exposure["answers"], exposure["article_ids"]
    if (
        not topics.keys() <= set(TOPICS)
        or any(type(v) is not int or v < 1 for v in topics.values())
        or sum(topics.values()) != WORD_COUNT
        or type(exposure["direct"]) is not int
        or not 0 <= exposure["direct"] <= WORD_COUNT
        or len(answers) != WORD_COUNT
        or len(set(answers)) != WORD_COUNT
        or any(not isinstance(a, str) for a in answers)
        or len(articles) != WORD_COUNT
        or any(type(a) not in (str, int) for a in articles)
    ):
        raise ValueError("Invalid puzzle exposure")


def _observed_counts(row, priors):
    # The integer deltas are sufficient to rescore every reached slot.
    before, after = row["state_before"], row["state_after"]
    probabilities = policy.rates(before)
    policy.rates(after)
    if after["round"] != row["round"]:
        raise ValueError("Incorrect update number")
    delta = {}
    for cell in policy.CELLS:
        old, new = before["counts"][cell], after["counts"][cell]
        hits, misses = new[0] - old[0], new[1] - old[1]
        if hits < 0 or misses < 0:
            raise ValueError("Decreasing learned counts")
        delta[cell] = hits, misses
    attempts = sum(h + m for h, m in delta.values())
    correct = sum(h for h, _ in delta.values())
    scores = row["adaptive"]
    if attempts != scores["attempts"] or correct != sum(scores["solved"].values()):
        raise ValueError("Observed attempts and counts do not agree")
    for key, rates in (("brier", probabilities), ("frozen_brier", priors)):
        error = math.fsum(h * (1 - rates[k]) ** 2 + m * rates[k] ** 2 for k, (h, m) in delta.items())
        if not math.isclose(error / attempts, scores[key], abs_tol=1e-12, rel_tol=1e-12):
            raise ValueError("Brier score does not match the pre-update forecast")
    return probabilities, delta


class _Block:
    """Keep the same matched comparison for each block and the whole stream."""

    def __init__(self):
        self.overall, self.matched = _Pairs(), _Pairs()
        self.trials = self.complete = 0

    def add(self, row):
        self.overall.add(row)
        self.trials += row["round"] == 1
        self.complete += row["round"] == ROUNDS
        if row["round"] > 1:
            self.matched.add(row)

    def report(self):
        totals = self.overall.report()
        return {
            "trials": self.trials,
            "completed_trials": self.complete,
            "pairs": totals["pairs"],
            "adaptive": totals["adaptive"],
            "control": totals["control"],
            "matched": self.matched.report(),
        }


class SuiteSummary:
    """Accumulate a full run or an ordered prefix, without retaining its records."""

    def __init__(self):
        self._overall = _Block()
        self._blocks = {}
        self._editions = {}
        self._base_pools = {}
        self._search_totals = Counter()
        self._sets = set()
        self._generation = None
        self._rounds = [_Pairs() for _ in range(ROUNDS)]
        self._readers = {who: _Reader() for who in _READERS}
        self._exposures = {key: _Exposure() for key in _SIDES}
        self._calibration = {"adaptive": _Calibration(), "frozen": _Calibration()}
        self._initial = policy.initial_state()
        self._priors = policy.rates(self._initial)
        self._dates = Counter()
        self._plays = self._unique = 0
        self._settings = self._index = self._day = self._block = None
        self._step = 0
        self._state = self._initial

    def _validate(self, row):
        trial, step, block = row["index"], row["round"], row["block"]
        _integer(trial, "trial", 0)
        _integer(step, "round", 1)
        _integer(row["seed"], "seed")
        _integer(row["selection_seed"], "selection seed", 0)
        _integer(row["sample_size"], "sample size", 1)
        _integer(row["actual_plays"], "actual plays", 0)
        if block is not None:
            _integer(block, "block index", 0)
        day = _day(row["date"])
        settings = row["seed"], row["sample_size"]
        if self._settings is not None and settings != self._settings:
            raise ValueError("Cannot mix seeds or sample sizes")
        if row["selection_seed"] != _selection_seed(row["seed"], trial, step):
            raise ValueError("Incorrect selection seed")
        first = trial != self._index
        if first and self._index is not None and (trial != self._index + 1 or self._step != ROUNDS):
            raise ValueError("Missing, incomplete or out-of-order trial")
        if step > ROUNDS or step != (1 if first else self._step + 1):
            raise ValueError("Duplicate or missing round")
        if row["state_before"] != (self._initial if first else self._state):
            raise ValueError("Inconsistent creator state")
        if not first and (block != self._block or day != self._day + timedelta(days=1)):
            raise ValueError("Each trial requires one block of consecutive days")
        search = row["search"]
        generation = search["offset"]
        _integer(generation, "construction offset", 0)
        _integer(search["seed"], "construction seed")
        if "reused_seed" in search:
            _integer(search["reused_seed"], "reused seed")
            if generation == 0 or search["reused_seed"] != search["seed"] - generation:
                raise ValueError("Invalid base search reuse")
            base = self._base_pools.get((block, step))
            if base and base != row["pool_digest"]:
                raise ValueError("Reused pool differs from its base search")
        for field in ("layouts", "combinations", "nodes"):
            _integer(search[field], field, 1)
        for field in ("edition_digest", "bank_digest", "budget"):
            if not isinstance(search[field], str) or not search[field]:
                raise ValueError("Missing search inputs")
        if not 1 <= row["layout_count"] <= min(row["sample_size"], search["layouts"]) or (
            not 1 <= row["combination_count"] <= search["combinations"]
        ):
            raise ValueError("Sample cannot exceed the construction pool")
        if self._generation is not None and generation not in (
            self._generation,
            self._generation + int(first),
        ):
            raise ValueError("Construction changed during a trial or skipped a search")
        sources = (
            search["edition_digest"],
            search["bank_digest"],
            search["budget"],
            search["seed"] - generation,
        )
        edition = day, sources, generation, row["manifest_digest"], row["pool_digest"], dict(search)
        old = self._editions.get((block, step))
        if old and (old[:2] != edition[:2] or (old[2] == generation and old != edition)):
            raise ValueError("Changed edition within a block")
        if type(row["changed"]) is not bool or row["changed"] != (row["choice_id"] != row["control_id"]):
            raise ValueError("Mismatched decision IDs")
        for key in ("choice_id", "control_id", "manifest_digest", "pool_digest", "sample_digest"):
            if not isinstance(row[key], str) or not row[key]:
                raise ValueError(f"Missing {key}")
        if type(row["layout_changed"]) is not bool or (row["layout_changed"] and not row["changed"]):
            raise ValueError("Invalid layout change")
        if row["actual_plays"] != _N * (1 + int(row["changed"])):
            raise ValueError("Inconsistent player execution count")
        adaptive, control = row["adaptive"], row["control"]
        if first and (
            row["changed"]
            or adaptive != control
            or row["exposure"]["adaptive"] != row["exposure"]["control"]
        ):
            raise ValueError("Day one must match its control")
        for side in _SIDES:
            _validate_scores(row[side], row["exposure"][side])
        if row["mean_distance_delta"] != adaptive["mean_distance"] - control["mean_distance"]:
            raise ValueError("Incorrect matched distance")
        if row["brier_delta"] != adaptive["brier"] - adaptive["frozen_brier"]:
            raise ValueError("Incorrect matched Brier score")
        if control["brier"] != control["frozen_brier"]:
            raise ValueError("Control must use frozen forecasts")
        if not row["changed"]:
            # An identical decision can still have a different forecast and forecast order.
            for key in (
                "solved",
                "attempts",
                "blanks",
                "gave_up",
                "unplayed",
                "order_pairs",
                "frozen_brier",
            ):
                if adaptive[key] != control[key]:
                    raise ValueError("Identical decisions require the same observed play")
            for key in ("answers", "article_ids", "topics", "direct", "stopped"):
                if row["exposure"]["adaptive"][key] != row["exposure"]["control"][key]:
                    raise ValueError("Identical decisions require the same exposure")
        probabilities, delta = _observed_counts(row, self._priors)
        return settings, edition, probabilities, delta

    def add(self, row: dict) -> None:
        """Validate one record before changing any totals. A rejected row can be retried."""
        try:
            settings, edition, probabilities, delta = self._validate(row)
        except (KeyError, TypeError, AttributeError) as exc:
            raise ValueError("Malformed suite record") from exc
        trial, step, block = row["index"], row["round"], row["block"]
        for cell, (hits, misses) in delta.items():
            self._calibration["adaptive"].add(cell, probabilities[cell], hits, hits + misses)
            self._calibration["frozen"].add(cell, self._priors[cell], hits, hits + misses)
        self._overall.add(row)
        if block not in self._blocks:
            self._blocks[block] = _Block()
        self._blocks[block].add(row)
        self._rounds[step - 1].add(row)
        for who in _READERS:
            self._readers[who].add(who, row)
        for side, key, other in (
            ("adaptive", "choice_id", "control"),
            ("control", "control_id", "adaptive"),
        ):
            exposure = self._exposures[side]
            identity = row["date"], row[key]
            if identity not in exposure.ids.counts and identity not in self._exposures[other].ids.counts:
                self._unique += 1
            exposure.add(*identity, row["exposure"][side])
        self._dates[row["date"]] += 1
        self._plays += row["actual_plays"]
        previous = self._editions.get((block, step))
        if edition[2] == 0:
            self._base_pools[block, step] = row["pool_digest"]
        if not previous or previous[2] != edition[2]:
            self._search_totals["pools"] += 1
            if "reused_seed" in row["search"]:
                self._search_totals["reused_pools"] += 1
            for name in ("layouts", "combinations", "nodes"):
                self._search_totals[name] += row["search"][name]
        if self._generation != edition[2]:
            self._search_totals["cycles"] += 1
        self._generation = edition[2]
        for side in _SIDES:
            # A different orientation or clue variant need not change the answers.
            self._sets.add(" ".join(sorted(row["exposure"][side]["answers"])))
        self._editions[block, step] = edition
        self._settings, self._index, self._step = settings, trial, step
        self._day, self._block, self._state = edition[0], block, deepcopy(row["state_after"])

    def report(self) -> dict:
        """Return an independent JSON snapshot. Ratios with no observations are null."""
        totals = self._overall.report()
        unique = {key: len(group.ids.counts) for key, group in self._exposures.items()}
        unique["combined"] = self._unique
        blocks = []
        for block, group in self._blocks.items():
            dates = [
                self._editions[block, i][0].isoformat()
                for i in range(1, ROUNDS + 1)
                if (block, i) in self._editions
            ]
            blocks.append({"block": block, "dates": dates, **group.report()})
        return {
            **totals,
            "dates": sorted(self._dates),
            "pairs_by_date": dict(sorted(self._dates.items())),
            "actual_plays": self._plays,
            "persona_comparisons": _N * totals["pairs"],
            "reused_plays": 2 * _N * totals["pairs"] - self._plays,
            "unique_puzzles": unique,
            "unique_answer_sets": len(self._sets),
            "construction": {
                k: self._search_totals[k]
                for k in ("cycles", "pools", "layouts", "combinations", "nodes", "reused_pools")
                if k != "reused_pools" or self._search_totals[k]
            },
            "unique_plays": _N * self._unique,
            "rounds": [{"round": i, **group.report()} for i, group in enumerate(self._rounds, 1)],
            "blocks": blocks,
            "personas": {who: reader.report() for who, reader in self._readers.items()},
            "exposure": {key: group.report() for key, group in self._exposures.items()},
            "calibration": {key: group.report() for key, group in self._calibration.items()},
        }


def summarize(records: Iterable[dict]) -> dict:
    """Consume a run once, including a possible partial final trial."""
    summary = SuiteSummary()
    for row in records:
        summary.add(row)
    return summary.report()
