"""Project public inputs and judge the reader's committed guesses."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
from contextlib import closing
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

from . import reader

_RULES = {
    "sports_fan": ("sports", 3),
    "entertainment_fan": ("entertainment", 4),
    "current_affairs_fan": ("current_affairs", 6),
}
PERSONAS = tuple(_RULES)
_SCRIPT = Path(__file__).with_name("reader.py").resolve()
_TIMEOUT = 90
_MOVE_KEYS = {"word", "guess", "pattern", "score", "margin", "reason", "evidence", "alternatives"}


def _canonical(data):
    return json.dumps(
        data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")


def _digest(data):
    return hashlib.sha256(_canonical(data)).hexdigest()


def _board(puzzle):
    """Project by allowlist. Derive lengths geometrically, even with no key."""
    mask = ["".join("#" if c == "#" else "." for c in row) for row in puzzle["grid"]]
    if len(mask) != 9 or any(len(row) != 9 for row in mask):
        raise ValueError("Expected a 9 by 9 grid")
    slots = []
    for word in puzzle["words"]:
        slot = {k: word[k] for k in ("id", "direction", "row", "col", "clue")}
        direction = slot["direction"]
        if (
            direction not in ("across", "down")
            or not re.fullmatch(r"[1-9]\d?[AD]", slot["id"], flags=re.ASCII)
            or slot["id"][-1] != direction[0].upper()
            or type(slot["row"]) is not int
            or type(slot["col"]) is not int
            or not isinstance(slot["clue"], str)
            or not slot["clue"].strip()
        ):
            raise ValueError("Invalid public slot")
        row, col = slot["row"] - 1, slot["col"] - 1
        length = 0
        while 0 <= row < 9 and 0 <= col < 9 and mask[row][col] == ".":
            row += direction == "down"
            col += direction == "across"
            length += 1
        if length < 3:
            raise ValueError("Expected a run of at least three squares")
        slot["length"] = length
        slots.append(slot)
    if len(slots) != 8 or len({s["id"] for s in slots}) != 8:
        raise ValueError("Expected eight distinct slots")
    slots.sort(key=lambda s: (int(s["id"][:-1]), s["id"][-1]))
    return {"mask": mask, "slots": slots}


def _reading(articles, persona):
    if persona not in _RULES:
        raise ValueError("Unknown reader")
    topic, _ = _RULES[persona]
    stories = []
    for article in articles:
        title = article["title"]
        if not isinstance(title, str) or not title.strip():
            raise ValueError("Missing headline")
        visible = {"title": title}
        if article["topic"] == topic:
            body = article["body"]
            if not isinstance(body, str) or not body.strip():
                raise ValueError("Missing full article for a specialist")
            visible["body"] = body
        stories.append(visible)
    stories.sort(key=lambda s: (s["title"], s.get("body", "")))
    return stories


def project(puzzle: dict, articles: list[dict], persona: str) -> dict:
    """Public input only. Neither selection order nor topic metadata is preserved."""
    return {**_board(puzzle), "reading": _reading(articles, persona)}


def _isolated(view):
    """One process per play. No passing of the referee, answer key or file handles."""
    command = [sys.executable, "-I", "-S", "-B", "-X", "utf8", "-u", str(_SCRIPT)]
    env = {k: v for k, v in os.environ.items() if k.upper() in {"SYSTEMROOT", "WINDIR"}}
    with (
        tempfile.TemporaryDirectory(prefix="john-reader-") as cwd,
        subprocess.Popen(
            command,
            cwd=cwd,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            close_fds=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ) as proc,
    ):
        timer = threading.Timer(_TIMEOUT, proc.kill)
        timer.daemon = True
        timer.start()
        try:
            proc.stdin.write(_canonical(view) + b"\n")
            proc.stdin.flush()
            while True:
                line = proc.stdout.readline(8192)
                if not line.endswith(b"\n"):
                    raise RuntimeError("Missing or oversized reader reply")
                feedback = yield json.loads(line)
                proc.stdin.write(_canonical(feedback) + b"\n")
                proc.stdin.flush()
                if feedback["stop"]:
                    proc.stdin.close()
                    if proc.wait(timeout=5) or proc.stdout.read(1):
                        raise RuntimeError("Reader failed to finish cleanly")
                    return
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()


def _valid_score(value):
    return type(value) in (int, float) and 0 <= value <= 1


def _check_move(move, untried, confirmed):
    """A protocol failure invalidates a play. It never counts as a blank."""
    if (
        not isinstance(move, dict)
        or move.keys() != _MOVE_KEYS
        or not isinstance(move["word"], str)
        or move["word"] not in untried
    ):
        raise ValueError("Unknown or repeated slot, or malformed reply")
    positions = untried[move["word"]]
    pattern = "".join(confirmed.get(cell, ".") for cell in positions)

    def fits(value):
        return (
            isinstance(value, str)
            and len(value) == len(pattern)
            and re.fullmatch("[A-Z]+", value)
            and re.fullmatch(pattern, value)
        )

    if move["pattern"] != pattern or (move["guess"] != "" and not fits(move["guess"])):
        raise ValueError("Guess conflicts with length or confirmed letters")
    if (
        not _valid_score(move["score"])
        or not _valid_score(move["margin"])
        or not isinstance(move["reason"], str)
        or not move["reason"]
        or not isinstance(move["evidence"], str)
        or not isinstance(move["alternatives"], list)
        or len(move["alternatives"]) > 3
    ):
        raise ValueError("Invalid reader explanation")
    for option in move["alternatives"]:
        if (
            not isinstance(option, dict)
            or option.keys() != {"word", "score"}
            or not fits(option["word"])
            or not _valid_score(option["score"])
        ):
            raise ValueError("Invalid alternative")
    return positions


def play(
    puzzle: dict, articles: list[dict], persona: str, *, isolated: bool = True, on_attempt=None
) -> tuple[dict, dict]:
    """Return the official record and a separate evidence trace for this reader."""
    view = project(puzzle, articles, persona)
    session = _isolated(view) if isolated else reader.decisions(view)
    return _judge(puzzle, persona, view, session, on_attempt)


@dataclass(frozen=True, slots=True, repr=False)
class _Prepared:
    """Only the immutable news projection and its index survive between dev plays."""

    persona: str
    _texts: tuple[tuple[str, str], ...]
    _index: reader._Index

    def play(self, puzzle: dict, *, on_attempt=None) -> tuple[dict, dict]:
        """Development only. Allocate new rankings and boards for every puzzle."""
        reading = [{"title": t, "body": b} if b else {"title": t} for t, b in self._texts]
        view = {**_board(puzzle), "reading": reading}
        session = reader.decisions(view, index=self._index)
        return _judge(puzzle, self.persona, view, session, on_attempt)


def prepare(articles: list[dict], persona: str) -> _Prepared:
    """Compile one reader's news once for repeated, nonisolated development plays."""
    reading = _reading(articles, persona)
    texts = tuple((s["title"], s.get("body", "")) for s in reading)
    return _Prepared(persona, texts, reader.index_reading(reading))


def _judge(puzzle, persona, view, session, on_attempt):
    key = {word["id"]: word["answer"] for word in puzzle["words"]}
    _, limit = _RULES[persona]
    untried = {s["id"]: reader.cells(s) for s in view["slots"]}
    confirmed = {}
    streak = solved = 0
    attempts = []
    audit = {
        "board_hash": _digest({"mask": view["mask"], "slots": view["slots"]}),
        "view_hash": _digest(view),
        "evidence_counts": {
            "headlines": len(view["reading"]),
            "full_articles": sum("body" in story for story in view["reading"]),
        },
        "attempts": [],
    }
    with closing(session):
        move = next(session, None)
        while True:
            positions = _check_move(move, untried, confirmed)
            word, guess = move["word"], move["guess"]
            del untried[word]
            attempts.append({"word": word, "guess": guess})
            hit = bool(guess) and guess == key[word]
            if hit:
                solved += 1
                streak = 0
                confirmed.update(zip(positions, guess, strict=True))
            else:
                streak += 1
            item = {**move, "hit": hit, "streak": streak}
            audit["attempts"].append(item)
            if on_attempt is not None:
                on_attempt(deepcopy(item))
            gave_up = streak == limit
            stop = gave_up or not untried
            try:
                move = session.send({"hit": hit, "stop": stop})
            except StopIteration:
                if not stop:
                    raise RuntimeError("Reader stopped early") from None
                break
            if stop:
                raise RuntimeError("Reader continued after stop")
    record = {"persona": persona, "attempts": attempts, "words_solved": solved, "gave_up": gave_up}
    return record, audit
