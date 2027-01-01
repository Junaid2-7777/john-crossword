"""After-play audit of all slot orders for one reader on a completed puzzle.

The caller supplies the frozen index of this reader's projected articles. Only
the order changes. The key checks proposals here and never enters the reader.
"""

from __future__ import annotations

from collections import defaultdict
from functools import lru_cache
from math import factorial
from typing import NamedTuple

from solver import reader, referee

_ALL = (1 << 8) - 1
_SLOTS = tuple(tuple(i for i in range(8) if mask & (1 << i)) for mask in range(_ALL + 1))
_SUBSETS = tuple(tuple(s for s in range(mask + 1) if s & mask == s) for mask in range(_ALL + 1))
_PERMUTATIONS = tuple(map(factorial, range(9)))


class _Slot(NamedTuple):
    name: str
    answer: str
    neighbors: int
    guesses: dict[int, str]

    def rule(self):
        """Only the hit patterns affect counts. Constant rules need no neighbor mask."""
        wins = tuple(mask for mask, guess in self.guesses.items() if guess == self.answer)
        if not wins:
            return 0, ()
        if len(wins) == len(self.guesses):
            return 0, (0,)
        return self.neighbors, wins


def _slots(puzzle, index):
    """Compute the unchanged proposal once per distinct set of crossing hits."""
    board = referee._board(puzzle)["slots"]
    key = {word["id"]: word["answer"] for word in puzzle["words"]}
    positions = [reader.cells(s) for s in board]
    owners = defaultdict(int)
    for i, cells in enumerate(positions):
        for cell in cells:
            owners[cell] |= 1 << i

    for i, slot in enumerate(board):
        name = slot["id"]
        letters = "".join(puzzle["grid"][r - 1][c - 1] for r, c in positions[i])
        if (
            letters != key[name]
            or not letters.isascii()
            or not letters.isalpha()
            or not letters.isupper()
        ):
            raise ValueError("The answer must agree with every grid letter")
        crosses = [owners[cell] ^ (1 << i) for cell in positions[i]]
        neighbors = 0
        for mask in crosses:
            neighbors |= mask
        ranked = reader._rank(index, slot["clue"], slot["length"])
        guesses = {}
        for hits in _SUBSETS[neighbors]:
            pattern = "".join(
                letter if hits & mask else "." for letter, mask in zip(letters, crosses, strict=True)
            )
            guesses[hits] = reader._propose(name, pattern, ranked)["guess"]
        yield _Slot(name, letters, neighbors, guesses)


def _trace(slots, order, limit):
    hits = streak = 0
    attempts = []
    for i in order:
        slot = slots[i]
        guess = slot.guesses[hits & slot.neighbors]
        attempts.append({"word": slot.name, "guess": guess})
        if guess == slot.answer:
            hits |= 1 << i
            streak = 0
        else:
            streak += 1
            if streak == limit:
                break
    return hits, {
        "order": [slots[i].name for i in order],
        "attempts": attempts,
        "gave_up": streak == limit,
    }


def _actual(puzzle, persona, slots, limit):
    plays = puzzle.get("plays")
    if not isinstance(plays, list) or not all(isinstance(p, dict) for p in plays):
        raise ValueError("Expected the recorded reader plays")
    matches = [p for p in plays if p.get("persona") == persona]
    if len(matches) != 1:
        raise ValueError("Expected one completed play for this reader")
    play = matches[0]
    attempts = play.get("attempts")
    if not isinstance(attempts, list) or not 1 <= len(attempts) <= 8:
        raise ValueError("Expected one to eight attempts")
    ids = {slot.name: i for i, slot in enumerate(slots)}
    try:
        order = tuple(ids[a["word"]] for a in attempts)
    except (KeyError, TypeError) as exc:
        raise ValueError("Unknown slot in recorded order") from exc
    if len(set(order)) != len(order):
        raise ValueError("Repeated slot in recorded order")
    # Completing a short prefix exposes an illegal early exit as well as
    # verifying the precise attempt at which a legitimate stop was required.
    hits, trace = _trace(slots, order + tuple(i for i in range(8) if i not in order), limit)
    if (
        trace["attempts"] != attempts
        or play.get("gave_up") is not trace["gave_up"]
        or type(play.get("words_solved")) is not int
        or play["words_solved"] != hits.bit_count()
    ):
        raise ValueError("Recorded play disagrees with the proposals or stopping rule")
    return hits


@lru_cache(maxsize=2048)
def _distribution(rules, limit):
    """Cache only mechanical hit conditions and the stop limit, never text or plays."""
    available = {}

    def enabled(hits):
        if hits not in available:
            available[hits] = sum(1 << i for i, (mask, wins) in enumerate(rules) if hits & mask in wins)
        return available[hits]

    # A correct proposal survives further true crossing letters. Its score
    # stays fixed, competitors can only disappear and a full pattern is exact.
    # Thus every possible hit lies in this closure. Playing these layers first
    # attains the bound without any intervening misses.
    closure = 0
    waves = []
    while new := enabled(closure) & ~closure:
        waves.append(_SLOTS[new])
        closure |= new

    scores, stops, attempts = [0] * 9, [0] * 9, [0] * 9
    examples = [None] * 9

    def finish(score, stopped, tried, count, prefix, tail):
        # Every permutation of the remaining suffix gives this same result.
        mass = count * _PERMUTATIONS[len(tail)]
        scores[score] += mass
        attempts[tried] += mass
        if stopped:
            stops[score] += mass
        if examples[score] is None:
            examples[score] = prefix + tail

    # Equal (untried, hits, streak) states have identical futures. Retain
    # their total multiplicity and one deterministic prefix for display.
    states = {(_ALL, 0, 0): [1, ()]}
    for tried in range(8):
        following = {}
        for (remaining, hits, streak), (count, path) in states.items():
            choices = _SLOTS[remaining]
            correct = enabled(hits) & remaining
            score = hits.bit_count()
            if not correct:
                # Misses reveal no letters, so no later hit can be enabled.
                until_stop = tried + limit - streak
                finish(score, until_stop <= 8, min(8, until_stop), count, path, choices)
                continue
            if correct == remaining:
                finish(score + len(choices), False, 8, count, path, choices)
                continue
            for i in choices:
                bit = 1 << i
                tail = remaining ^ bit
                if correct & bit:
                    state = (tail, hits | bit, 0)
                elif streak + 1 == limit:
                    finish(score, True, tried + 1, count, path + (i,), _SLOTS[tail])
                    continue
                else:
                    state = (tail, hits, streak + 1)
                if state in following:
                    following[state][0] += count
                else:
                    following[state] = [count, path + (i,)]
        states = following
        if not states:
            break

    if (
        sum(scores) != _PERMUTATIONS[8]
        or sum(attempts) != _PERMUTATIONS[8]
        or max(i for i, n in enumerate(scores) if n) != closure.bit_count()
    ):
        raise ValueError("Order counts disagree with the crossing closure")
    return tuple(scores), tuple(stops), tuple(attempts), closure, tuple(waves), tuple(examples)


def analyze(puzzle, persona, index, *, detail=False):
    """Count scores across all 8! orders, including permutations of untried suffixes.

    Scores and stops are indexed by solved count. Attempts is indexed by the
    number tried. Optional witnesses use score strings and retain all eight IDs
    in order, with the actual (possibly shorter) attempted prefix separately.
    """
    if persona not in referee.PERSONAS:
        raise ValueError("Unknown reader")
    limit = referee._RULES[persona][1]
    slots = tuple(_slots(puzzle, index))
    actual = _actual(puzzle, persona, slots, limit)
    rules = tuple(slot.rule() for slot in slots)
    scores, stops, attempts, closure, waves, examples = _distribution(rules, limit)
    if actual & ~closure or not scores[actual.bit_count()]:
        raise ValueError("Recorded hits fall outside the attainable set")
    report = {
        "scores": list(scores),
        "stops": list(stops),
        "attempts": list(attempts),
        "actual": actual.bit_count(),
        "first_wave": len(waves[0]) if waves else 0,
        "ceiling": closure.bit_count(),
        "waves": [[slots[i].name for i in wave] for wave in waves],
    }
    if detail:
        witnesses = {}
        for score, order in enumerate(examples):
            if order is not None:
                hits, trace = _trace(slots, order, limit)
                if hits.bit_count() != score:
                    raise ValueError("Witness fails to attain its saved score")
                witnesses[str(score)] = trace
        report["witnesses"] = witnesses
    return report
