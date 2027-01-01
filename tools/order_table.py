"""Compact records for the retrospective order check. One row per verified trial."""

from __future__ import annotations

import re

from creator.validation import LIMITS
from engine import order_effect, suite
from engine.library import DEVELOPMENT
from news.edition import digest
from solver.referee import PERSONAS
from tools.order_counts import Summary, validate_board

REPORT = "order_study.json"
TABLE = "order_outcomes.jsonl.gz"
HASH = re.compile(r"[0-9a-f]{64}")


def _triplet(values, kind):
    return type(values) is list and len(values) == len(PERSONAS) and all(type(n) is kind for n in values)


def validate_record(record):
    """No article text, guesses or solution keys belong in the benchmark file."""
    if not isinstance(record, list) or len(record) != 6:
        raise ValueError("Expected one dated order record")
    day, choice, proof, lengths, stopped, board = record
    if (
        day not in DEVELOPMENT
        or not all(isinstance(s, str) and HASH.fullmatch(s) for s in (choice, proof))
        or not _triplet(lengths, int)
        or not _triplet(stopped, bool)
    ):
        raise ValueError("Invalid date, choice, fingerprint or count in order record")
    validate_board(board)
    for who, result, tried, stop in zip(PERSONAS, board, lengths, stopped, strict=True):
        actual, first, scores, stops, attempts = result
        limit = LIMITS[who]
        # On a stop, the last misses must come after the last hit. An initial
        # hit cannot become incorrect, so all missing initial hits are untried.
        latest = min((actual + 1) * limit, 8 - max(0, first - actual))
        if (
            not actual <= tried <= 8
            or not attempts[tried]
            or (tried < 8 and not stop)
            or (stop and not actual + limit <= tried <= latest)
            or (stop and tried == 8 and sum(stops) == sum(attempts[:-1]))
            or not (stops[actual] if stop else scores[actual] - stops[actual])
        ):
            raise ValueError("The actual play must be among the attainable outcomes")


def validate_row(row):
    if not isinstance(row, list) or len(row) != 4:
        raise ValueError("Expected an order-study trial")
    number, fingerprint, pairs, fresh = row
    if (
        type(number) is not int
        or number < 1
        or not isinstance(fingerprint, str)
        or not HASH.fullmatch(fingerprint)
        or type(pairs) is not list
        or len(pairs) != suite.ROUNDS - 1
        or any(
            not isinstance(pair, list)
            or len(pair) != 2
            or any(type(i) is not int or i < 0 for i in pair)
            for pair in pairs
        )
        or not isinstance(fresh, list)
        or len(fresh) > 2 * len(pairs)
    ):
        raise ValueError("Invalid order-study trial or board references")
    for board in fresh:
        validate_record(board)


def _measure(side, edition, code):
    puzzle = side["puzzle"]
    by_reader = {play["persona"]: play for play in puzzle["plays"]}
    records = []
    for who in PERSONAS:
        # This immutable index was actually used by the immediately preceding
        # practice play. It has the original budget and topic projection.
        stats = order_effect.analyze(puzzle, who, edition._prepared[who]._index)
        records.append([stats[k] for k in ("actual", "first_wave", "scores", "stops", "attempts")])
    return [
        puzzle["news_date"],
        side["choice"]["id"],
        code,
        [len(by_reader[who]["attempts"]) for who in PERSONAS],
        [by_reader[who]["gave_up"] for who in PERSONAS],
        records,
    ]


def _binding(side):
    """Trial labels and creator forecasts may differ. Require identical reader evidence."""
    puzzle = side["puzzle"]
    return digest([puzzle[k] for k in ("news_date", "grid", "words", "plays")] + [side["audits"]])


def _seal(headers):
    return digest([header["digest"] for header in headers])


class Table:
    """Bind each result to its first observed position and require a contiguous table."""

    def __init__(self):
        self.boards = []
        self.indices = {}
        self.stats = Summary()
        self.trials = 0

    def capture(self, headers, choices):
        fresh = []
        pending = {}

        def register(side, edition):
            key = (side["puzzle"]["news_date"], side["choice"]["id"])
            proof = _binding(side)
            if key in self.indices:
                seq = self.indices[key]
                expected = self.boards[seq][2]
            elif key in pending:
                seq, expected = pending[key]
            else:
                seq = len(self.boards) + len(fresh)
                pending[key] = (seq, proof)
                fresh.append(_measure(side, edition, proof))
                return seq
            if proof != expected:
                raise ValueError("A repeated board changed its reading, attempts or clues")
            return seq

        pairs = [
            [register(pair, edition), register(pair["control"], edition)] for edition, pair in choices
        ]
        return [self.trials + 1, _seal(headers), pairs, fresh]

    def _resolve(self, index, fresh):
        if index == len(self.boards):
            board = next(fresh, None)
            if board is None or tuple(board[:2]) in self.indices:
                raise ValueError("Missing or repeated order distribution")
            self.indices[tuple(board[:2])] = index
            self.boards.append(board)
        if index >= len(self.boards):
            raise ValueError("A board refers to a future order distribution")
        return self.boards[index]

    def add(self, row, headers):
        validate_row(row)
        trial, code, pairs, additions = row
        if (
            trial != self.trials + 1
            or len(headers) != suite.ROUNDS
            or code != _seal(headers)
            or any(h["trial"] != trial or h["round"] != i for i, h in enumerate(headers, 1))
            or headers[0]["changed"]
        ):
            raise ValueError("Order results and registered trial fingerprints differ")
        fresh = iter(additions)
        for header, (left, right) in zip(headers[1:], pairs, strict=True):
            learning = self._resolve(left, fresh)
            fixed = self._resolve(right, fresh)
            tried = sum(learning[3])
            if (
                learning[0] != header["date"]
                or fixed[0] != header["date"]
                or learning[1] != header["choice_id"]
                or (left != right) != header["changed"]
                or header["plays"] != (6 if left != right else 3)
                or [v[0] for v in learning[5]] != [header["scores"][who] for who in PERSONAS]
                or [v[0] for v in fixed[5]] != [header["control_scores"][who] for who in PERSONAS]
                or tried + (sum(fixed[3]) if left != right else 0) != header["attempts"]
                or header["skipped"] != 24 - tried
                or header["early_stops"] != sum(n < 8 for n in learning[3])
                or header["gave_up"] != sum(learning[4])
            ):
                raise ValueError("An order distribution differs from the original paired play")
            self.stats.add(header["date"], learning[5], fixed[5])
        if next(fresh, None) is not None:
            raise ValueError("Unused order distribution")
        self.trials += 1
