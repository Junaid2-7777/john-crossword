"""Choose one shared crossword, then learn only from its observed attempts.

The creator receives editorially approved candidates and legal layouts. Ranking
never queries a player. The only persistent estimator state is a set of hit and miss counts.
All public inputs and outputs are JSON values so archived rounds can be replayed.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import math
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import NamedTuple

from .validation import CORE_TOPICS, LIMITS, TOPICS, WORD_COUNT, check_play, scan

CELLS = ("full_direct", "full_indirect", "headline_direct", "headline_indirect", "headline_partial")
_PRIORS = ((5, 1), (4, 2), (4, 2), (2, 4), (3, 3))
_READERS = tuple(f"{topic}_fan" for topic in CORE_TOPICS)
_TOLERANCE = 1e-12
_GRID_FIELDS = ("id", "direction", "row", "col", "answer")
_WORD_FIELDS = (*_GRID_FIELDS, "clue", "topic", "article_id", "cue", "variant_index")
_NAME_REQUEST = re.compile(
    r"\b(?:first|last) name\b|^(?:before|after) .+ in the (?:name of |.+['’]s name\b)", re.IGNORECASE
)
_MAX_PERSONAL = 4
_MAX_NAME_REQUESTS = 2
_PERSONAL_RULES = frozenset(("role_name", "named_subject", "batting", "bowling", "cast", "contract"))


def _personal(item, variant):
    name = bool(_NAME_REQUEST.search(variant["clue"]))
    personal = name or item.get("person", False) or str(variant.get("rule", "")) in _PERSONAL_RULES
    return name, personal


def mandatory_groups(candidates):
    """An answer consumes a slot in a group only if every possible wording does."""
    names, people = set(), set()
    for item in candidates:
        requests, personal = zip(*(_personal(item, v) for v in item["variants"]), strict=True)
        if all(requests):
            names.add(item["answer"])
        if all(personal):
            people.add(item["answer"])
    return ((names, _MAX_NAME_REQUESTS), (people, _MAX_PERSONAL))


def _digest(value) -> str:
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def initial_state() -> dict:
    """Each new run starts with six observations per cell, including the prior."""
    return {"round": 0, "counts": {cell: list(pair) for cell, pair in zip(CELLS, _PRIORS, strict=True)}}


def rates(state: dict) -> dict[str, float]:
    """Validate a checkpoint and derive unrounded smoothed hit probabilities."""
    if not isinstance(state, dict) or set(state) != {"round", "counts"}:
        raise ValueError("expected a creator checkpoint with round and counts")
    if type(state["round"]) is not int or state["round"] < 0:
        raise ValueError("round must be a nonnegative integer")
    counts = state["counts"]
    if not isinstance(counts, dict) or set(counts) != set(CELLS):
        raise ValueError("expected a count pair for each clue group")
    result = {}
    for name in CELLS:
        pair = counts[name]
        if (
            not isinstance(pair, list)
            or len(pair) != 2
            or any(type(v) is not int or v < 1 for v in pair)
        ):
            raise ValueError(f"{name} requires two positive integers")
        result[name] = pair[0] / sum(pair)
    return result


def distance(solved: int) -> int:
    """Word count outside the inclusive 5–6 target."""
    return max(0, 5 - solved, solved - 6)


def _objective(distances) -> float:
    return math.fsum(distances) / len(_READERS) + 0.5 * max(distances)


class _Estimate(NamedTuple):
    distribution: tuple[float, ...]
    stop_probability: float
    expected_distance: float
    expected_solved: float


@lru_cache(maxsize=2048)
def _prefix(ordered: tuple[float, ...], limit: int):
    """Share common prefixes of the sorted probability paths across many layouts."""
    if not ordered:
        return {(0, 0): 1.0}, (0.0,) * (WORD_COUNT + 1)
    active, stopped = _prefix(ordered[:-1], limit)
    totals = list(stopped)
    following = {}
    p = ordered[-1]
    for (solved, streak), mass in active.items():
        hit = (solved + 1, 0)
        following[hit] = following.get(hit, 0.0) + mass * p
        if streak + 1 == limit:
            totals[solved] += mass * (1 - p)
        else:
            # A nonzero streak has exactly one predecessor.
            following[solved, streak + 1] = mass * (1 - p)
    return following, tuple(totals)


@lru_cache(maxsize=8192)
def _estimate(ordered: tuple[float, ...], limit: int) -> _Estimate:
    """Propagate mass over (solved, consecutive misses), absorbing every stop."""
    active, stopped = _prefix(ordered, limit)
    totals = list(stopped)
    stop = math.fsum(totals)  # Includes a last-slot stop.
    for (solved, _), mass in active.items():
        totals[solved] += mass
    return _Estimate(
        tuple(totals),
        stop,
        math.fsum(mass * distance(k) for k, mass in enumerate(totals)),
        math.fsum(mass * k for k, mass in enumerate(totals)),
    )


def _cell(persona: str, word: dict) -> str:
    access = "full" if word["topic"] + "_fan" == persona else "headline"
    if access == "headline" and word.get("partial"):
        return "headline_partial"
    return f"{access}_{word['cue']}"


def _forecast(words: list[dict], probabilities: dict[str, float]) -> dict:
    result = {}
    for who in _READERS:
        cells = {word["id"]: _cell(who, word) for word in words}
        probs = {slot: probabilities[name] for slot, name in cells.items()}
        # scan() returned numeric order, across before down. Python's sort is stable.
        order = sorted(probs, key=probs.get, reverse=True)
        estimate = _estimate(tuple(probs[slot] for slot in order), LIMITS[who])
        result[who] = {
            "cells": cells,
            "word_probs": probs,
            "order": order,
            "distribution": list(estimate.distribution),
            "stop_probability": estimate.stop_probability,
            "expected_distance": estimate.expected_distance,
            "expected_solved": estimate.expected_solved,
            "in_band_probability": math.fsum(estimate.distribution[5:7]),
        }
    return result


def _quality(record: dict) -> float:
    value = record.get("quality")
    if type(value) not in (int, float) or not 0 <= value <= 1:
        raise ValueError("quality must be a number in [0, 1]")
    return float(value)


def _index(candidates: list[dict]) -> dict[str, dict]:
    index = {}
    for item in candidates:
        answer = item.get("answer")
        if not isinstance(answer, str) or not re.fullmatch(r"[A-Z]{3,9}", answer) or answer in index:
            raise ValueError("each candidate must have a unique 3–9 letter uppercase answer")
        if item.get("topic") not in TOPICS:
            raise ValueError(f"{answer} has an invalid topic")
        for field in ("article_id", "event_id"):
            value = item.get(field)
            if type(value) not in (int, str) or not str(value).strip():
                raise ValueError(f"{answer} requires a {field}")
        _quality(item)
        variants = item.get("variants")
        if not isinstance(variants, list) or len(variants) not in (1, 2):
            raise ValueError(f"{answer} needs one or two variants")
        for variant in variants:
            if type(variant.get("partial", False)) is not bool:
                raise ValueError(f"{answer} needs a boolean partial hint flag")
            if variant.get("cue") not in ("direct", "indirect"):
                raise ValueError(f"{answer} needs an explicit direct or indirect cue")
            if not isinstance(variant.get("clue"), str) or not variant["clue"].strip():
                raise ValueError(f"{answer} needs a nonempty clue")
            _quality(variant)
        index[answer] = item
    return index


def _choice_id(grid, words) -> str:
    rows = [[word[field] for field in _WORD_FIELDS] for word in words]
    partial = [i for i, word in enumerate(words) if word.get("partial")]
    return _digest([grid, rows, partial] if partial else [grid, rows])


def _crossings(words: list[dict], topics: list[str]) -> tuple[list[int], int]:
    """Crossings per word and count of intersections between different topics."""
    cells = {}
    counts = [0] * WORD_COUNT
    mixed = 0
    for i, word in enumerate(words):
        down = word["direction"] == "down"
        for offset in range(len(word["answer"])):
            cell = word["row"] + offset * down, word["col"] + offset * (not down)
            if cell in cells:
                j = cells[cell]
                counts[i] += 1
                counts[j] += 1
                mixed += topics[i] != topics[j]
            cells[cell] = i
    return counts, mixed


class _Option(NamedTuple):
    word: dict
    quality: float
    direct_bit: int
    opening_bit: int
    pattern_bit: int
    gap: bool
    name_request: bool
    personal: bool


class _Tier(NamedTuple):
    """Smaller is better. Coverage takes priority over the two blank limits."""

    missing_topics: int
    gap_limit: int
    detail_gaps: int


@dataclass(slots=True)
class _Layout:
    key: str
    digest: str
    grid: list[str]
    crossings: int
    combinations: int
    best: dict[tuple, tuple]
    options: list[dict[int, dict]]
    tier: _Tier | None


def _prepare(layout, slots, index, stats, key, *, rescue=False) -> _Layout | None:
    answers = {word["answer"] for word in slots}
    if len(answers) != WORD_COUNT or not answers.issubset(index):
        return None
    items = [index[word["answer"]] for word in slots]
    topics = [item["topic"] for item in items]
    missing = len(set(CORE_TOPICS).difference(topics))
    if missing > (len(CORE_TOPICS) - 2 if rescue else 0):
        return None
    if len({item["event_id"] for item in items}) != WORD_COUNT:
        return None
    if rescue and len({item["article_id"] for item in items}) != WORD_COUNT:
        return None

    counts, mixed = _crossings(slots, topics)
    crossings = sum(counts) // 2
    if type(layout.get("crossings")) is not int or crossings != layout["crossings"]:
        raise ValueError("layout crossings differ from the grid")

    openings = {}
    patterns = {}
    choices = []
    for i, (slot, item) in enumerate(zip(slots, items, strict=True)):
        allowed = []
        for j, variant in enumerate(item["variants"]):
            clue = variant["clue"]
            tokens = re.findall(r"[A-Za-z]+", clue.upper())
            # The checker strips all punctuation/spaces for a clue's own answer.
            # For *other* entries, only reject complete words, not substrings.
            if (
                not tokens
                or slot["answer"].lower() in re.sub("[^a-z]", "", clue.lower())
                or answers.intersection(tokens)
            ):
                stats["rejected_variants"] += 1
                continue
            word = {
                **slot,
                "topic": item["topic"],
                "article_id": item["article_id"],
                "clue": clue,
                "cue": variant["cue"],
                "variant_index": j,
            }
            if variant.get("partial"):
                word["partial"] = True
            opening_bit = openings.setdefault(tokens[0], 1 << len(openings))
            direct_bit = 1 << i if variant["cue"] == "direct" else 0
            # Preserve the original rule for tie breaks and personal clue limits.
            rule = str(variant.get("rule", ""))
            pattern_bit = patterns.setdefault(rule, 1 << len(patterns))
            name, personal = _personal(item, variant)
            allowed.append(
                _Option(
                    word,
                    _quality(variant),
                    direct_bit,
                    opening_bit,
                    pattern_bit,
                    "___" in clue,
                    name,
                    personal,
                )
            )
        choices.append(allowed)
    possible = math.prod(map(len, choices))
    if not possible:
        return None

    # Each bit denotes a slot. A persona sees full text for one topic only.
    full = [sum(1 << i for i, t in enumerate(topics) if t == subject) for subject in CORE_TOPICS]
    balanced = sum(mask.bit_count() >= 2 for mask in full)
    one_cross = sum(1 << i for i, count in enumerate(counts) if count == 1)
    abbreviations = [item.get("kind") == "abbreviation" for item in items]
    quality = _quality(layout)
    base = quality + math.fsum(_quality(item) for item in items) / WORD_COUNT
    best = {}
    tier = None
    combinations = 0
    for combination in itertools.product(*choices):
        direct = partial = starts = forms = gaps = names = people = mechanical = 0
        cue_quality = 0.0
        for i, option in enumerate(combination):
            direct |= option.direct_bit
            if option.word.get("partial"):
                partial |= 1 << i
            starts |= option.opening_bit
            forms |= option.pattern_bit
            gaps += option.gap
            names += option.name_request
            people += option.personal
            mechanical += option.name_request or option.gap or abbreviations[i]
            cue_quality += option.quality
        if names > _MAX_NAME_REQUESTS or people > _MAX_PERSONAL or (gaps > 2 and not rescue):
            continue
        if rescue:
            # Decide the least relaxation before computing any reader forecasts.
            # Only a marked title extract receives the headline preference.
            details = sum(
                option.gap
                and items[i]["variants"][option.word["variant_index"]].get("rule") != "headline_gap"
                for i, option in enumerate(combination)
            )
            current = _Tier(missing, max(2, gaps), details)
            if tier is not None and current > tier:
                continue
            if tier != current:
                tier = current
                best.clear()
                combinations = 0
        combinations += 1
        profile = tuple(
            (
                (mask & direct).bit_count(),
                (mask & ~direct).bit_count(),
                (~mask & direct & ~partial).bit_count(),
                WORD_COUNT - (mask | direct | partial).bit_count(),
                (~mask & partial).bit_count(),
            )
            for mask in full
        )
        # All choices in this profile have the same loss for every possible
        # checkpoint. Keep its editorial winner for this layout, before sampling.
        score = (base + cue_quality / WORD_COUNT) / 3
        rank = (
            -balanced,
            max(0, mechanical - 2),
            max(0, people - 3),
            gaps,
            -forms.bit_count(),
            names,
            (one_cross & ~direct).bit_count(),
            -mixed,
            -starts.bit_count(),
            -score,
            key,
            tuple(option.word["variant_index"] for option in combination),
        )
        if profile not in best or rank < best[profile]:
            best[profile] = rank

    stats["rejected_combinations"] += possible - combinations
    if not combinations:
        return None
    identity = [key, quality, [(item["event_id"], _quality(item)) for item in items], choices]
    if any(abbreviations):
        identity.append(abbreviations)
    if rescue:
        identity.append([[v.get("rule") for v in item["variants"]] for item in items])
    return _Layout(
        key,
        _digest(identity),
        list(layout["grid"]),
        crossings,
        combinations,
        best,
        [{o.word["variant_index"]: o.word for o in row} for row in choices],
        tier,
    )


def _rank(profiles: dict, probabilities: dict) -> tuple:
    """Evaluate each reader's distinct count vector only once per selection."""
    rates_by_cell = tuple(probabilities[name] for name in CELLS)
    order = sorted(range(len(CELLS)), key=rates_by_cell.__getitem__, reverse=True)
    losses = {}
    cache = [{} for _ in _READERS]
    limits = [LIMITS[who] for who in _READERS]
    for profile in profiles:
        costs = []
        for counts, limit, memo in zip(profile, limits, cache, strict=True):
            if counts not in memo:
                path = tuple(rates_by_cell[i] for i in order for _ in range(counts[i]))
                memo[counts] = _estimate(path, limit).expected_distance
            costs.append(memo[counts])
        losses[profile] = _objective(costs)

    def best():
        minimum = min(losses.values())
        tied = [p for p, loss in losses.items() if loss <= minimum + _TOLERANCE]
        profile = min(tied, key=profiles.__getitem__)
        return losses.pop(profile), profiles[profile]

    winner = best()
    return winner, best() if losses else None


class NoEligibleLayouts(ValueError):
    """The inputs were valid but none of the layouts passed the editorial checks."""


class Pool:
    """State-independent daily choices, reused across rehearsal seeds and controls."""

    def __init__(self, layouts: list[dict], candidates: list[dict], *, rescue_limit: int | None = None):
        if rescue_limit is not None and (type(rescue_limit) is not int or rescue_limit < 1):
            raise ValueError("rescue_limit must be a positive integer")
        index = _index(candidates)
        self._layouts = {}
        self.rescue_tier = None
        qualities = {}
        answers = {}
        stats = {"rejected_variants": 0, "rejected_combinations": 0}
        for layout in layouts:
            grid = layout.get("grid")
            slots = scan(grid)
            listed = layout.get("words")
            if (
                len(slots) != WORD_COUNT
                or not isinstance(listed, list)
                or [{k: w.get(k) for k in _GRID_FIELDS} for w in listed] != slots
            ):
                raise ValueError("expected eight ordered slots matching the grid")
            key = _digest(grid)
            if key in self._layouts:
                if _quality(layout) != qualities[key]:
                    raise ValueError("duplicate layout has conflicting quality")
                continue
            prepared = _prepare(layout, slots, index, stats, key, rescue=rescue_limit is not None)
            if prepared is not None:
                self._layouts[key] = prepared
                qualities[key] = _quality(layout)
                answers[key] = tuple(sorted(word["answer"] for word in slots))
        if not self._layouts:
            raise NoEligibleLayouts("no eligible layouts remain after topic, event and clue checks")
        if rescue_limit is not None:
            # A second search can rediscover an answer set in another orientation.
            # Keep its highest quality grid, and cap the pool before any sampling.
            tier = min(item.tier for item in self._layouts.values())
            self.rescue_tier = dict(tier._asdict())
            kept = {}
            seen = set()
            for key in sorted(self._layouts, key=lambda k: (-qualities[k], k)):
                item = self._layouts[key]
                if item.tier != tier or answers[key] in seen or len(kept) >= rescue_limit:
                    stats["rejected_combinations"] += item.combinations
                    continue
                seen.add(answers[key])
                kept[key] = item
            self._layouts = kept
        self._keys = sorted(self._layouts)
        digests = [self._layouts[key].digest for key in self._keys]
        self.digest = _digest(digests if self.rescue_tier is None else [self.rescue_tier, digests])
        self._full_profiles = self._merge(self._keys)
        self.stats = {
            **stats,
            "layout_count": len(self._layouts),
            "combination_count": sum(item.combinations for item in self._layouts.values()),
            "signature_count": len(self._full_profiles),
            "rejected_layouts": len(layouts) - len(self._layouts),
            "answer_set_count": len({answers[key] for key in self._keys}),
        }

    def _merge(self, keys):
        profiles = {}
        for key in keys:
            for profile, rank in self._layouts[key].best.items():
                if profile not in profiles or rank < profiles[profile]:
                    profiles[profile] = rank
        return profiles

    def _board(self, rank):
        *_, negative_quality, key, indices = rank
        layout = self._layouts[key]
        words = [dict(row[i]) for row, i in zip(layout.options, indices, strict=True)]
        return {
            "id": _choice_id(layout.grid, words),
            "layout_id": key,
            "quality": -negative_quality,
            "crossings": layout.crossings,
            "grid": list(layout.grid),
            "words": words,
        }

    def select(self, state: dict, *, seed: int = 0, sample_size: int | None = None) -> dict:
        """Sample layouts before scoring. The same seed always means the same subset."""
        probabilities = rates(state)
        if type(seed) is not int:
            raise ValueError("seed must be an integer")
        keys = self._keys
        if sample_size is not None:
            if type(sample_size) is not int or sample_size < 1:
                raise ValueError("sample_size must be a positive integer")
            if sample_size < len(keys):

                def priority(key):
                    return hashlib.sha256(f"{seed}:{key}".encode()).digest()

                keys = sorted(sorted(keys, key=priority)[:sample_size])
        profiles = self._full_profiles if keys is self._keys else self._merge(keys)
        combinations = sum(self._layouts[key].combinations for key in keys)
        (loss, winner), alternate = _rank(profiles, probabilities)
        board = self._board(winner)
        runner_up = None
        if alternate is not None:
            other_loss, rank = alternate
            other = self._board(rank)
            runner_up = {
                "id": other["id"],
                "layout_id": other["layout_id"],
                "loss": other_loss,
                "quality": other["quality"],
                "different_profile": True,
            }
        return {
            **board,
            "pool_digest": self.digest,
            "sample_digest": _digest([self.digest, keys]),
            "state_digest": _digest(state),
            "loss": loss,
            "forecast": _forecast(board["words"], probabilities),
            "frozen_forecast": _forecast(board["words"], rates(initial_state())),
            "selection": {
                "seed": seed,
                "layout_count": len(keys),
                "combination_count": combinations,
                "signature_count": len(profiles),
                "runner_up": runner_up,
            },
        }


def _observations(choice: dict, plays: list[dict]) -> list[dict]:
    """Reconstruct labels from a sealed choice and three complete, legal traces."""
    try:
        words = choice["words"]
        if _choice_id(choice["grid"], words) != choice["id"] or len(words) != WORD_COUNT:
            raise ValueError("word data changed after selection")
        entries = {word["id"]: word for word in words}
        answers = {slot: word["answer"] for slot, word in entries.items()}
        if not isinstance(plays, list) or len(plays) != len(_READERS):
            raise ValueError("need all three plays")
        by_reader = {play["persona"]: play for play in plays}
        if set(by_reader) != set(_READERS):
            raise ValueError("expected one play per reader")
    except (TypeError, KeyError) as error:
        raise ValueError("missing or invalid selection or play record") from error

    observations = []
    for who in _READERS:
        play = by_reader[who]
        check_play(play, who, answers, entries=entries)
        for attempt in play["attempts"]:
            slot = attempt["word"]
            guess = attempt["guess"]
            observations.append(
                {
                    "persona": who,
                    "word": slot,
                    "cell": _cell(who, entries[slot]),
                    "hit": guess == answers[slot],
                    "blank": guess == "",
                }
            )
    return observations


def explain_update(before: dict, after: dict, delta: dict) -> str:
    """Describe verified count increments without applying a learning update."""
    biggest = max(CELLS, key=lambda name: abs(after[name] - before[name]))
    attempts = sum(sum(pair) for pair in delta.values())
    hits = sum(pair[0] for pair in delta.values())
    skipped = len(_READERS) * WORD_COUNT - attempts
    explanation = f"{hits} correct in {attempts} attempts. "
    if skipped:
        explanation += f"Excluded {skipped} unplayed {'slot' if skipped == 1 else 'slots'}. "
    if after[biggest] == before[biggest]:
        explanation += "All estimated rates held steady."
    else:
        name = {
            "full_direct": "The direct clue rate with full text",
            "full_indirect": "The indirect clue rate with full text",
            "headline_direct": "The strong headline hint rate",
            "headline_partial": "The partial headline hint rate",
            "headline_indirect": "The low headline hint rate",
        }[biggest]
        direction = "rose" if after[biggest] > before[biggest] else "fell"
        explanation += (
            f"{name} {direction} from {before[biggest]:.1%} to {after[biggest]:.1%} "
            f"after {delta[biggest][0]} hits in {sum(delta[biggest])} attempts."
        )
    return explanation


def update(state: dict, choice: dict, plays: list[dict]) -> tuple[dict, dict]:
    """Advance by a single full round without mutating the checkpoint or traces."""
    before = rates(state)
    if choice.get("state_digest") != _digest(state):
        raise ValueError("stale selection or wrong checkpoint")
    observations = _observations(choice, plays)
    delta = {name: [0, 0] for name in CELLS}
    for obs in observations:
        delta[obs["cell"]][0 if obs["hit"] else 1] += 1
    counts = {
        name: [n + added for n, added in zip(state["counts"][name], delta[name], strict=True)]
        for name in CELLS
    }
    new_state = {"round": state["round"] + 1, "counts": counts}
    after = rates(new_state)
    return new_state, {
        "round": new_state["round"],
        "rates_before": before,
        "rates_after": after,
        "delta": delta,
        "observations": observations,
        "explanation": explain_update(before, after, delta),
    }


def metrics(choice: dict, plays: list[dict]) -> dict:
    """Score actual distance and paired, pre-update Brier error on reached slots."""
    observations = _observations(choice, plays)
    solved = dict.fromkeys(_READERS, 0)
    attempts = {who: [] for who in _READERS}
    errors = {"forecast": 0.0, "frozen_forecast": 0.0}
    for item in observations:
        who, word, hit = item["persona"], item["word"], item["hit"]
        solved[who] += hit
        attempts[who].append(word)
        for key in errors:
            prediction = choice[key][who]["word_probs"][word]
            if type(prediction) not in (float, int) or not 0 <= prediction <= 1:
                raise ValueError("invalid word probability")
            errors[key] += (prediction - hit) ** 2
    distances = {who: distance(count) for who, count in solved.items()}
    # Count pairwise reversals among reached clues only. Early stops leave the
    # relative order of unvisited slots unknown, just like their success labels.
    inversions = pairs = 0
    for who, words in attempts.items():
        order = choice["forecast"][who]["order"]
        for left, right in itertools.combinations(words, 2):
            pairs += 1
            inversions += order.index(left) > order.index(right)
    n = len(observations)
    unplayed = {who: WORD_COUNT - len(words) for who, words in attempts.items()}
    return {
        "solved": solved,
        "distances": distances,
        "mean_distance": sum(distances.values()) / len(_READERS),
        "worst_distance": max(distances.values()),
        "loss": _objective(distances.values()),
        "in_band": sum(d == 0 for d in distances.values()),
        "gave_up": sum(play["gave_up"] for play in plays),
        "early_stops": sum(count > 0 for count in unplayed.values()),
        "unplayed": unplayed,
        "attempts": n,
        "blanks": sum(item["blank"] for item in observations),
        "skipped": len(_READERS) * WORD_COUNT - n,
        "brier": errors["forecast"] / n,
        "frozen_brier": errors["frozen_forecast"] / n,
        "order_reversals": inversions,
        "order_pairs": pairs,
    }


def compare(choice: dict, plays: list[dict], control_choice: dict, control_plays: list[dict]) -> dict:
    """Contrast paired selections. Negative distance and Brier deltas favor learning."""
    if any(choice[key] != control_choice[key] for key in ("pool_digest", "sample_digest")):
        raise ValueError("control must use the same pool and subset")
    if control_choice["state_digest"] != _digest(initial_state()):
        raise ValueError("control must use frozen initial counts")
    adaptive = metrics(choice, plays)
    control = metrics(control_choice, control_plays)
    changed = choice["id"] != control_choice["id"]
    if changed and choice["state_digest"] == control_choice["state_digest"]:
        raise ValueError("day one must reproduce the initial choice")
    if not changed:

        def traces(records):
            return {record["persona"]: record["attempts"] for record in records}

        if traces(plays) != traces(control_plays):
            raise ValueError("same puzzle must reproduce deterministic attempts")
    words = {w["answer"]: w["clue"] for w in choice["words"]}
    frozen = {w["answer"]: w["clue"] for w in control_choice["words"]}
    return {
        "adaptive": adaptive,
        "control": control,
        "changed": changed,
        "layout_changed": choice["layout_id"] != control_choice["layout_id"],
        "answers_added": sorted(words.keys() - frozen.keys()),
        "answers_removed": sorted(frozen.keys() - words.keys()),
        "clues_changed": sorted(w for w in words.keys() & frozen.keys() if words[w] != frozen[w]),
        "mean_distance_delta": adaptive["mean_distance"] - control["mean_distance"],
        # Forecast quality compares both states on the exact same selected clues.
        "brier_delta": adaptive["brier"] - adaptive["frozen_brier"],
    }
