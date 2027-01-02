"""An eight-word crossword, its reading list and reproducible candidate pools."""

import random
import string

from creator.validation import CORE_TOPICS

CHAIN = [
    "TEAM#####",
    "I#P#I####",
    "M#EASY###",
    "E#X#L#S##",
    "####ECHO#",
    "######I##",
    "#####OPAL",
    "#########",
    "#########",
]
_FACTS = (
    ("1A", "TEAM", 1, 1, "cedar penalty"),
    ("1D", "TIME", 1, 1, "midnight release"),
    ("2D", "APEX", 1, 3, "frost cargo"),
    ("3D", "ISLE", 2, 5, "balloon launch"),
    ("4A", "EASY", 3, 3, "holiday rescue"),
    ("5D", "SHIP", 4, 7, "turning circle"),
    ("6A", "ECHO", 5, 5, "original series"),
    ("7A", "OPAL", 7, 6, "rainbow mineral"),
)
CHAIN_WORDS = [answer for _, answer, *_ in _FACTS]


def candidates(answers):
    return [
        {
            "answer": answer,
            "article_id": i,
            "event_id": f"story-{i}",
            "topic": CORE_TOPICS[i % 3],
            "quality": 0.95,
            "variants": [{"clue": f"Q {i}", "cue": "direct", "quality": 0.95}],
        }
        for i, answer in enumerate(answers)
    ]


def synthetic(size, seed=117):
    """Generate repeatable nonsense strings. Never touches article data."""
    rng = random.Random(seed)
    answers = {}
    while len(answers) < size:
        answer = "".join(rng.choices(string.ascii_uppercase, k=rng.randint(3, 9)))
        answers[answer] = None
    pool = candidates(answers)
    for entry in pool:
        entry["quality"] = rng.uniform(0.65, 1)
    return pool


def fixture():
    """Purposefully small, fully checkable crossword with a shared 1A/1D start."""
    day = "2026-12-18"
    puzzle = {"puzzle_id": "practice", "news_date": day, "grid": CHAIN.copy(), "words": []}
    articles = []
    for key, answer, row, col, clue in _FACTS:
        source = {
            "title": f"{answer} {clue}",
            "published_date": day,
            "url": f"https://example.invalid/{key}",
        }
        articles.append({**source, "topic": "other", "body": "SEALED"})
        puzzle["words"].append(
            {
                "id": key,
                "direction": "across" if key.endswith("A") else "down",
                "row": row,
                "col": col,
                "clue": clue,
                "answer": answer,
                "topic": "other",
                "source": source,
            }
        )
    return puzzle, articles
