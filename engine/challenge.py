"""Grade a human's ordered guesses against a saved puzzle without writing any state."""

from __future__ import annotations

import re

from creator.validation import LIMITS, check_play
from solver.reader import cells


def _marked(word, guess, answers):
    return {"word": word, "guess": guess, "hit": guess == answers[word]}


def _comparison(puzzle, who, answers, entries):
    # Preserve the recorded order and guesses. Derive hits afresh and omit all audit fields.
    saved = [play for play in puzzle["plays"] if play["persona"] == who]
    if len(saved) != 1:
        raise ValueError("Expected one saved play for this reader")
    play = saved[0]
    check_play(play, who, answers, entries=entries)
    return {
        "solved": play["words_solved"],
        "gave_up": play["gave_up"],
        "attempts": [_marked(a["word"], a["guess"], answers) for a in play["attempts"]],
    }


def grade(puzzle: dict, body: dict) -> dict:
    """Recompute the submitted prefix. A reader comparison requires a terminal play."""
    if not isinstance(body, dict) or set(body) != {"persona", "attempts"}:
        raise ValueError("Supply a reader and an ordered list of attempts")
    who, attempts = body["persona"], body["attempts"]
    if not isinstance(who, str) or who not in LIMITS:
        raise ValueError("Choose a reader")
    entries = {w["id"]: w for w in puzzle["words"]}
    answers = {key: w["answer"] for key, w in entries.items()}
    if not isinstance(attempts, list) or len(attempts) > len(entries):
        raise ValueError("Supply at most one attempt per clue")
    limit = LIMITS[who]
    marked, tried, confirmed = [], set(), {}
    streak = solved = 0
    for item in attempts:
        if streak == limit:
            raise ValueError("The challenge ended at the reader’s miss limit")
        if not isinstance(item, dict) or set(item) != {"word", "guess"}:
            raise ValueError("Supply only the clue ID and guess for each attempt")
        word, guess = item["word"], item["guess"]
        if not isinstance(word, str) or word not in entries or word in tried:
            raise ValueError("Choose an untried clue on this puzzle")
        tried.add(word)
        length = len(answers[word])
        if not isinstance(guess, str) or (
            guess and (len(guess) != length or not re.fullmatch("[A-Z]+", guess))
        ):
            raise ValueError("Use a complete uppercase guess or leave it blank")
        positions = cells({**entries[word], "length": length})
        if guess and any(confirmed.get(c, g) != g for c, g in zip(positions, guess, strict=True)):
            raise ValueError("Keep letters confirmed by earlier hits")
        mark = _marked(word, guess, answers)
        marked.append(mark)
        if mark["hit"]:
            solved += 1
            streak = 0
            confirmed.update(zip(positions, guess, strict=True))
        else:
            streak += 1
    gave_up = streak == limit
    complete = gave_up or len(tried) == len(entries)
    comparison = None
    if complete:
        record = {**body, "words_solved": solved, "gave_up": gave_up}
        check_play(record, who, answers, entries=entries)
        comparison = _comparison(puzzle, who, answers, entries)
    return {
        "solved": solved,
        "streak": streak,
        "limit": limit,
        "gave_up": gave_up,
        "complete": complete,
        "attempts": marked,
        "comparison": comparison,
    }
