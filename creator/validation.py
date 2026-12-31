"""Independently reconstruct a crossword and replay its submitted attempts."""

import re
from datetime import date
from urllib.parse import urlsplit

SIZE = 9
WORD_COUNT = 8
CORE_TOPICS = ("sports", "entertainment", "current_affairs")
TOPICS = (*CORE_TOPICS, "other")
LIMITS = {"sports_fan": 3, "entertainment_fan": 4, "current_affairs_fan": 6}


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _text(obj: dict, field: str, where: str) -> str:
    value = obj.get(field)
    _require(
        isinstance(value, str) and bool(value.strip()),
        f"{where} needs a nonempty {field}",
    )
    return value


def scan(grid: list[str]) -> list[dict]:
    """Find maximal runs and number their starts, independently of any entry list."""
    _require(
        isinstance(grid, list)
        and len(grid) == SIZE
        and all(isinstance(line, str) and re.fullmatch(r"[A-Z#]{9}", line) for line in grid),
        "grid must be a list of nine 9-character rows containing only A-Z and #",
    )
    runs = []
    covered = set()
    for down in (False, True):
        lines = ("".join(col) for col in zip(*grid, strict=True)) if down else grid
        for index, line in enumerate(lines):
            for match in re.finditer(r"[A-Z]{2,}", line):
                start = match.start()
                row, col = (start, index) if down else (index, start)
                _require(
                    len(match[0]) >= 3,
                    f"two-letter run at row {row + 1}, col {col + 1}",
                )
                runs.append((row, col, down, match[0]))
                for pos in range(start, match.end()):
                    covered.add((pos, index) if down else (index, pos))

    _require(bool(runs), "empty grid")
    _require(len(covered) == sum(SIZE - row.count("#") for row in grid), "uncovered letter")
    # Every pair of adjacent cells belongs to a maximal run. With coverage
    # proved above, this flood fill also proves connectivity between words.
    pending = [covered.pop()]
    while pending:
        r, c = pending.pop()
        for cell in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
            if cell in covered:
                covered.remove(cell)
                pending.append(cell)
    _require(not covered, "disconnected grid")

    words = []
    starts = {}
    for row, col, down, answer in sorted(runs):
        number = starts.setdefault((row, col), len(starts) + 1)
        words.append(
            {
                "id": f"{number}{'D' if down else 'A'}",
                "direction": "down" if down else "across",
                "row": row + 1,
                "col": col + 1,
                "answer": answer,
            }
        )
    return words


def _check_source(source: dict, day: str, word_id: str) -> None:
    _require(isinstance(source, dict), f"{word_id} needs a source")
    _text(source, "title", word_id)
    url = _text(source, "url", word_id)
    _require(
        url.startswith(("http://", "https://")) and not re.search(r"[\s\x00-\x1f\x7f\\]", url),
        f"{word_id} needs a valid source URL",
    )
    parts = urlsplit(url)
    host = parts.hostname
    _require(
        bool(host) and parts.username is None and parts.port != 0 and not parts.netloc.endswith(":"),
        f"{word_id} has an invalid source URL",
    )
    if ":" not in host:  # urlsplit already checks bracketed IPv6 literals
        labels = host.rstrip(".").encode("idna").decode("ascii").split(".")
        _require(
            all(re.fullmatch(r"[a-zA-Z0-9](?:[-a-zA-Z0-9]*[a-zA-Z0-9])?", label) for label in labels),
            f"{word_id} has an invalid source host",
        )
    _require(source.get("published_date") == day, f"{word_id} has a different source date")


def check_play(
    play: dict,
    who: str,
    answers: dict[str, str],
    *,
    entries: dict[str, dict] | None = None,
) -> None:
    """Replay one persona. Supplying entries also checks confirmed crossings."""
    _require(isinstance(play, dict), "expected a play object")
    _require(
        isinstance(who, str) and who in LIMITS and play.get("persona") == who,
        "wrong persona",
    )
    attempts = play.get("attempts")
    _require(isinstance(attempts, list), f"{who} needs a list of attempts")
    tried = set()
    known = set()
    streak = solved = 0
    limit = LIMITS[who]
    for attempt in attempts:
        _require(streak < limit, f"{who} kept playing after giving up")
        _require(isinstance(attempt, dict), f"{who} has a malformed attempt")
        word_id = _text(attempt, "word", who)
        _require(word_id in answers, f"{who} attempted unknown word {word_id}")
        _require(word_id not in tried, f"{who} repeated word {word_id}")
        tried.add(word_id)
        guess = attempt.get("guess")
        answer = answers[word_id]
        _require(
            isinstance(guess, str)
            and (guess == "" or (len(guess) == len(answer) and re.fullmatch("[A-Z]+", guess))),
            f"{who} needs a blank or {len(answer)} uppercase letters for {word_id}",
        )
        if entries is not None and guess:
            word = entries[word_id]
            dr, dc = (1, 0) if word["direction"] == "down" else (0, 1)
            for offset, letter in enumerate(guess):
                cell = (word["row"] + dr * offset, word["col"] + dc * offset)
                _require(
                    cell not in known or letter == answer[offset],
                    f"{who} contradicted a confirmed crossing in {word_id}",
                )
                if guess == answer:
                    known.add(cell)
        if guess == answer:
            solved += 1
            streak = 0
        else:
            streak += 1

    stopped = streak == limit
    _require(stopped or len(tried) == len(answers), f"{who} ended play prematurely")
    _require(play.get("gave_up") is stopped, f"{who} has incorrect gave_up")
    _require(
        type(play.get("words_solved")) is int and play["words_solved"] == solved,
        f"{who} should report {solved} words_solved",
    )


def validate(puzzle: dict, *, final: bool = False) -> None:
    """Raise ValueError for invalid wire data. Factual checks happen upstream."""
    _require(isinstance(puzzle, dict), "expected a puzzle object")
    puzzle_id = _text(puzzle, "puzzle_id", "puzzle")
    if final:
        _require(puzzle_id in ("final-1", "final-2", "final-3"), "invalid final puzzle_id")
    day = _text(puzzle, "news_date", "puzzle")
    _require(date.fromisoformat(day).isoformat() == day, "news_date must use YYYY-MM-DD")
    expected = {word["id"]: word for word in scan(puzzle.get("grid"))}
    words = puzzle.get("words")
    _require(
        isinstance(words, list) and len(words) == len(expected) == WORD_COUNT,
        "exactly eight words required in both grid and list",
    )
    entries = {}
    answers = {}
    for word in words:
        _require(isinstance(word, dict), "expected a word object")
        word_id = _text(word, "id", "word")
        _require(word_id in expected, f"unknown or repeated word {word_id}")
        for field, value in expected.pop(word_id).items():
            _require(
                type(word.get(field)) is type(value) and word[field] == value,
                f"{word_id} {field} differs from grid",
            )
        answer = word["answer"]
        _require(answer not in answers.values(), f"duplicate answer {answer}")
        answers[word_id] = answer
        entries[word_id] = word
        _require(word.get("topic") in TOPICS, f"{word_id} has an unknown topic")
        clue = _text(word, "clue", word_id)
        _require(
            answer.lower() not in re.sub("[^a-z]", "", clue.lower()),
            f"{word_id} clue contains the answer",
        )
        _check_source(word.get("source"), day, word_id)

    plays = puzzle.get("plays")
    _require(
        isinstance(plays, list) and len(plays) == len(LIMITS),
        "need one play per persona",
    )
    remaining = set(LIMITS)
    for play in plays:
        _require(isinstance(play, dict), "expected a play object")
        who = _text(play, "persona", "play")
        _require(who in remaining, f"unknown or repeated persona {who}")
        remaining.remove(who)
        check_play(play, who, answers, entries=entries)
