"""Exact dated choices for the counterbalanced practice schedule, in prefix order."""

from __future__ import annotations

import re
from itertools import islice, permutations
from math import perm

from creator import policy
from creator.validation import LIMITS, WORD_COUNT
from news.edition import digest
from solver.referee import PERSONAS

REPORT = "sequence_study.json"
TABLE = "sequence_table.jsonl.gz"
CHUNK = 500
_HEX = re.compile(r"[a-f0-9]{64}")
_BOARD = frozenset(("day", "choice", "scores", "attempts", "feedback", "trace"))


def _validate_board(board):
    """Each signed integer records a group and a hit (+) or miss (−) in play order."""
    if (
        not isinstance(board, dict)
        or set(board) != _BOARD
        or not isinstance(board["day"], str)
        or not re.fullmatch(r"\d{4}-\d\d-\d\d", board["day"])
        or any(
            not isinstance(board[k], str) or not _HEX.fullmatch(board[k]) for k in ("choice", "trace")
        )
        or any(
            not isinstance(board[k], list) or len(board[k]) != len(PERSONAS)
            for k in ("scores", "attempts", "feedback")
        )
    ):
        raise ValueError("Invalid sequence-study board or fingerprint")
    for idx, who in enumerate(PERSONAS):
        score, count, outcomes = (board[k][idx] for k in ("scores", "attempts", "feedback"))
        if (
            type(score) is not int
            or type(count) is not int
            or not isinstance(outcomes, list)
            or not 1 <= len(outcomes) == count <= WORD_COUNT
        ):
            raise ValueError("Expected one outcome per attempted slot")
        hits = streak = 0
        for code in outcomes:
            if type(code) is not int or not 1 <= abs(code) <= len(policy.CELLS) or streak == LIMITS[who]:
                raise ValueError("Unexpected clue group or feedback after a stop")
            streak = 0 if code > 0 else streak + 1
            hits += code > 0
        if hits != score or (count < WORD_COUNT and streak != LIMITS[who]):
            raise ValueError("Scores or stopping disagree with the feedback")


def validate_row(row):
    """Validate the public row before accepting it into the benchmark record."""
    if not isinstance(row, list) or len(row) != 5:
        raise ValueError("Expected a sequence-study checkpoint")
    depth, start, picks, boards, seal = row
    if (
        type(depth) is not int
        or not 0 <= depth <= 5
        or type(start) is not int
        or start < 0
        or not isinstance(picks, list)
        or not 1 <= len(picks) <= CHUNK
        or any(type(i) is not int or i < 0 for i in picks)
        or not isinstance(boards, list)
        or len(boards) > len(picks)
        or not isinstance(seal, str)
        or not _HEX.fullmatch(seal)
    ):
        raise ValueError("Invalid sequence position or checkpoint")
    for board in boards:
        _validate_board(board)


def chunks(n, updates):
    """Layer k tests every possible next date after each k-date training prefix."""
    for depth in range(updates + 1):
        it = permutations(range(n), depth + 1)
        while part := list(islice(it, CHUNK)):
            yield depth, part


def _counts(state):
    return tuple(value for name in policy.CELLS for value in state["counts"][name])


def _state(depth, counts):
    pairs = {cell: list(counts[2 * i : 2 * i + 2]) for i, cell in enumerate(policy.CELLS)}
    return {"round": depth, "counts": pairs}


def _advance(counts, board):
    values = list(counts)
    for outcomes in board["feedback"]:
        for code in outcomes:
            values[2 * (abs(code) - 1) + int(code < 0)] += 1
    return tuple(values)


def _play(edition, choice, day, state, *, training):
    result = edition.play(choice, puzzle_id="sequence-" + choice["id"], isolated=False)
    plays = result["puzzle"]["plays"]
    if training:
        after, change = policy.update(state, choice, plays)
        observations = change["observations"]
    else:
        # No continuation can use a sixth outcome to update the state.
        observations = policy._observations(choice, plays)
    by_person = {play["persona"]: play for play in plays}
    board = {
        "day": day,
        "choice": choice["id"],
        "scores": [by_person[p]["words_solved"] for p in PERSONAS],
        "attempts": [len(by_person[p]["attempts"]) for p in PERSONAS],
        "feedback": [
            [
                (policy.CELLS.index(obs["cell"]) + 1) * (1 if obs["hit"] else -1)
                for obs in observations
                if obs["persona"] == p
            ]
            for p in PERSONAS
        ],
        "trace": digest([result["puzzle"], result["audits"]]),
    }
    _validate_board(board)
    if training and after != _state(state["round"] + 1, _advance(_counts(state), board)):
        raise ValueError("Compact feedback does not reproduce the creator's own update")
    return board


class Table:
    """Selections depend on the next date and the counts from the ordered prefix alone."""

    def __init__(self, days, updates=5):
        self.days = tuple(days)
        if not 1 <= updates <= 5 or len(set(days)) != len(days) or len(days) <= updates:
            raise ValueError("Each schedule needs distinct training and test dates")
        self.updates = updates
        self.total = sum(perm(len(days), k + 1) for k in range(updates + 1))
        self.layers = [[] for _ in range(updates + 1)]
        self.done = 0
        self.attempts = 0
        self.boards = []
        self._index = {}
        self._selections = {}
        self._manifests = {}
        self._states = {(): _counts(policy.initial_state())}

    @property
    def plays(self):
        return len(self.boards) * len(PERSONAS)

    def _new(self, board):
        key = (board["day"], board["choice"])
        if key in self._index:
            raise ValueError("A repeated choice cannot add another play")
        self._index[key] = len(self.boards)
        self.boards.append(board)
        self.attempts += sum(board["attempts"])
        return len(self.boards) - 1

    def _select(self, edition, day, depth, counts):
        state = _state(depth, counts)
        choice = edition.select(state, seed=0, sample_size=None)
        if day not in self._manifests:
            self._manifests[day] = edition.manifest
        selected, manifest = choice["selection"], self._manifests[day]
        if (
            manifest["date"] != day
            or manifest["budget"] != "full"
            or manifest["layout_seed"] != 0
            or choice["manifest_digest"] != manifest["digest"]
            or choice["pool_digest"] != manifest["pool_digest"]
            or selected["layout_count"] != manifest["pool"]["layout_count"]
            or selected["combination_count"] != manifest["pool"]["combination_count"]
            or selected["state"] != state
            or selected["sample_size"] is not None
            or selected["seed"] != 0
        ):
            raise ValueError("Use the full original search and the actual prefix state")
        key = (day, choice["id"])
        if key in self._index:
            return self._index[key]
        return self._new(_play(edition, choice, day, state, training=depth < self.updates))

    def extend(self, depth, part, *, saved=None, editions=None):
        """Capture this batch or reconstruct its states without consulting a player."""
        if saved is not None:
            validate_row(saved)
            if saved[:2] != [depth, self.done] or len(saved[2]) != len(part):
                raise ValueError("Missing or out-of-order sequence checkpoint")
            fresh = iter(saved[3])
        start = len(self.boards)
        picks = []
        proof = []
        for j, seq in enumerate(part):
            day = self.days[seq[-1]]
            counts = self._states[seq[:-1]]
            key = (day, depth, counts)
            prior = self._selections.get(key)
            if saved is None:
                index = prior if prior is not None else self._select(editions[day], day, depth, counts)
            else:
                index = saved[2][j]
                if index == len(self.boards):
                    board = next(fresh, None)
                    if board is None:
                        raise ValueError("Sequence references a missing board")
                    self._new(board)
                if (
                    index >= len(self.boards)
                    or self.boards[index]["day"] != day
                    or (prior is not None and prior != index)
                ):
                    raise ValueError("Different choice for the same date and creator state")
            self._selections[key] = index
            picks.append(index)
            proof.append([seq, counts, index])
            if depth < self.updates:
                self._states[seq] = _advance(counts, self.boards[index])
        added = self.boards[start:]
        row = [depth, self.done, picks, added, digest([proof, added])]
        if saved is not None and (next(fresh, None) is not None or saved != row):
            raise ValueError("Changed sequence, feedback or prefix fingerprint")
        self.done += len(part)
        self.layers[depth].extend(picks)
        return row
