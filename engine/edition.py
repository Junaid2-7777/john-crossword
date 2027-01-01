"""One deterministic news edition, its construction pool and its blind plays."""

from __future__ import annotations

from collections import Counter, defaultdict
from copy import copy, deepcopy
from datetime import date
from functools import partial

from creator import layout, policy, validation
from news import edition as news
from solver import referee
from solver.reader import candidate_spans

_CAPS = {"full": None, "100": 100, "10": 10}
_SOURCE = ("title", "url", "published_date")
_WIRE_WORD = ("id", "direction", "row", "col", "answer", "clue", "topic")


def _require_text(obj, key):
    value = obj.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing {key}")
    return value


def _eligible(day, articles, candidates):
    """Check references, topic, date and availability before any budget is applied."""
    if date.fromisoformat(day).isoformat() != day:
        raise ValueError("Expected an edition date in YYYY-MM-DD")
    by_id = {}
    for story in articles:
        key = story.get("id")
        if type(key) not in (str, int) or not str(key).strip() or key in by_id:
            raise ValueError("Invalid or duplicate article ID")
        if story.get("topic") not in validation.TOPICS or story.get("published_date") != day:
            raise ValueError(f"Article {key} has an invalid topic or publication date")
        for field in ("title", "body", "url"):
            _require_text(story, field)
        by_id[key] = story

    by_article = defaultdict(list)
    seen = set()
    for item in candidates:
        answer = _require_text(item, "answer")
        key = item.get("article_id")
        if answer in seen:
            raise ValueError(f"Duplicate candidate {answer}")
        if key not in by_id or by_id[key]["topic"] != item.get("topic"):
            raise ValueError(f"Candidate {answer} refers to the wrong story or topic")
        quality = item.get("quality")
        if type(quality) not in (int, float) or not 0 <= quality <= 1:
            raise ValueError(f"Invalid candidate quality for {answer}")
        seen.add(answer)
        by_article[key].append(item)

    # Scan each source at most once per field, including stories supporting multiple words.
    for key, items in by_article.items():
        for field in ("title", "body"):
            missing = {item["answer"]: item for item in items}
            for word, start, end in candidate_spans(by_id[key][field]):
                if word not in missing:
                    continue
                item = missing[word]
                if "span" in item and (
                    not isinstance(item["span"], dict) or item["span"].get(field) != [start, end]
                ):
                    continue
                del missing[word]
                if not missing:
                    break
            if missing:
                raise ValueError(f"Unsupported in article {key} {field}: {sorted(missing)}")
    return by_article


def _subset(day, articles, by_article, cap):
    """Use the same per-topic ranking for both capped rehearsal sizes."""
    groups = defaultdict(list)
    for story in articles:
        groups[story["topic"]].append(story)

    def priority(story):
        key = story["id"]
        qualities = sorted((c["quality"] for c in by_article.get(key, ())), reverse=True)
        best, second = (qualities + [0, 0])[:2]
        return (not qualities, -(best + 0.2 * second), news.digest([day, story["topic"], key]))

    picked = []
    for topic in validation.TOPICS:
        group = groups[topic]
        if cap is not None:
            group = sorted(group, key=priority)[:cap]
        # Keep public presentation order independent of the private editorial ranking.
        picked.extend(sorted(group, key=lambda s: (str(s["id"]), type(s["id"]).__name__)))
    return picked


def _construct(candidates, *, seed, limit, max_nodes):
    """Freeze the least permissive usable pool before any selection or play."""
    layouts, stats = layout.generate(candidates, seed=seed, limit=limit, max_nodes=max_nodes)
    if layouts:
        try:
            return policy.Pool(layouts, candidates), stats, None
        except policy.NoEligibleLayouts:
            reason = "clue_checks"
    else:
        reason = "layout_search"

    present = {item["topic"] for item in candidates}
    topics = [t for t in validation.CORE_TOPICS if t in present]
    if len(topics) < len(validation.CORE_TOPICS):
        reason = "missing_candidate_topic"
    remaining = max_nodes - stats["nodes"]
    retry = None
    # Retain the original proposals. A second pass can reach past the initial
    # truncation, but it has only the unused nodes from the original budget.
    if len(topics) >= 2 and remaining >= validation.WORD_COUNT:
        # A geometrically legal grid can still have no usable set of clues.
        # Prune unavoidable name/people violations before spending more nodes.
        extra, retry = layout.generate(
            candidates,
            seed=seed,
            limit=2 * limit,
            max_nodes=remaining,
            min_topics=2,
            group_caps=policy.mandatory_groups(candidates),
        )
        layouts = layouts + extra
    fallback = {
        "reason": reason,
        "candidate_topics": topics,
        "search": retry,
        "total_nodes": stats["nodes"] + (retry["nodes"] if retry else 0),
        "proposals": len(layouts),
    }
    if layouts:
        try:
            pool = policy.Pool(layouts, candidates, rescue_limit=limit)
        except policy.NoEligibleLayouts:
            pass
        else:
            fallback["tier"] = dict(pool.rescue_tier)
            return pool, stats, fallback
    return None, stats, fallback


class Edition:
    """Own a fixed pool. All choices and results are independent of previous plays."""

    def __init__(
        self,
        pack: dict,
        bank: dict,
        *,
        budget: str = "full",
        layout_limit: int = 256,
        layout_seed: int = 0,
        max_nodes: int = 50_000,
    ):
        if budget not in _CAPS:
            raise ValueError("Budget must be 'full', '100' or '10' per topic")
        edition_digest = _require_text(pack, "digest")
        bank_digest = _require_text(bank, "digest")
        if bank.get("edition_digest") != edition_digest:
            raise ValueError("The clue bank belongs to a different edition")
        day = _require_text(pack, "date")
        self.pack = deepcopy(pack)
        candidates = deepcopy(bank["candidates"])
        all_articles = self.pack["articles"]
        by_article = _eligible(day, all_articles, candidates)
        selected = _subset(day, all_articles, by_article, _CAPS[budget])
        self._articles = [dict(a) for a in selected]
        self._by_id = {a["id"]: a for a in self._articles}
        self._candidates = sorted(
            (item for item in candidates if item["article_id"] in self._by_id),
            key=lambda item: item["answer"],
        )
        counts = Counter(story["topic"] for story in self._articles)
        self._manifest = {
            "date": day,
            "budget": budget,
            "edition_digest": edition_digest,
            "bank_digest": bank_digest,
            "article_ids": list(self._by_id),
            "counts": {topic: counts[topic] for topic in validation.TOPICS},
            "answers": [item["answer"] for item in self._candidates],
            "layout_limit": layout_limit,
            "layout_seed": layout_seed,
            "max_nodes": max_nodes,
        }
        self._search(layout_seed)
        self._prepared = {}
        self._alternate = None

    def _search(self, seed, *, refreshing=False):
        m = self._manifest
        pool, stats, fallback = _construct(
            self._candidates, seed=seed, limit=m["layout_limit"], max_nodes=m["max_nodes"]
        )
        if pool is None and not refreshing:
            raise ValueError(
                f"No valid layout for {m['date']} with budget {m['budget']}, "
                f"{len(self._candidates)} answers and {fallback['total_nodes']} search nodes"
            )
        if pool is None:
            # A refresh uses the same immutable articles and candidate bank as
            # its base. A failed search can reuse that already validated pool.
            # Never change the news, retry a score or skip a difficult date.
            prior = m.get("reuse", {})
            m["reuse"] = {
                "source_seed": prior.get("source_seed", m["layout_seed"]),
                "source_manifest": prior.get("source_manifest", m["digest"]),
                "attempt": stats,
                "failure": fallback,
            }
            m["layout_seed"] = seed
            del m["digest"]
            m["digest"] = news.digest(m)
            return
        self.pool = pool
        m.update(layout_seed=seed, pool_digest=pool.digest, pool=dict(pool.stats), layout=stats)
        m.pop("digest", None)
        m.pop("fallback", None)
        m.pop("reuse", None)
        if fallback is not None:
            m["fallback"] = fallback
        m["digest"] = news.digest(m)

    def for_search(self, offset: int):
        """Change only grid construction. Keep exactly one alternative per base edition.

        Practice trials may reuse the news projection and its immutable lexical index.
        Rebuilding the grid does not change the texts, estimates or earlier choices.
        """
        if type(offset) is not int or offset < 0:
            raise ValueError("Invalid construction search offset")
        if offset == 0:
            return self
        cached = self._alternate
        if cached is not None and cached[0] == offset:
            return cached[1]
        other = copy(self)
        other._alternate = None
        other._manifest = dict(self._manifest)
        other._search(self._manifest["layout_seed"] + offset, refreshing=True)
        self._alternate = (offset, other)
        return other

    @property
    def articles(self):
        return deepcopy(self._articles)

    @property
    def candidates(self):
        return deepcopy(self._candidates)

    @property
    def manifest(self):
        return deepcopy(self._manifest)

    def select(self, state: dict, *, seed: int = 0, sample_size: int | None = None) -> dict:
        """Seal selection inputs so a new process can verify the choice before play."""
        choice = self.pool.select(state, seed=seed, sample_size=sample_size)
        choice["edition_digest"] = self._manifest["edition_digest"]
        choice["manifest_digest"] = self._manifest["digest"]
        choice["selection"].update(state=deepcopy(state), sample_size=sample_size)
        return choice

    def _verify_choice(self, choice):
        try:
            selection = choice["selection"]
            expected = self.select(
                selection["state"], seed=selection["seed"], sample_size=selection["sample_size"]
            )
            if news.canonical(expected) != news.canonical(choice):
                raise ValueError("Choice does not match the sealed edition and selection inputs")
        except (TypeError, KeyError) as exc:
            raise ValueError("Malformed selection") from exc
        return expected

    def _puzzle(self, choice, puzzle_id):
        words = []
        for slot in choice["words"]:
            story = self._by_id[slot["article_id"]]
            word = {key: slot[key] for key in _WIRE_WORD}
            word["source"] = {key: story[key] for key in _SOURCE}
            words.append(word)
        return {
            "puzzle_id": puzzle_id,
            "news_date": self._manifest["date"],
            "grid": list(choice["grid"]),
            "words": words,
        }

    def play(self, choice: dict, *, puzzle_id: str, isolated: bool = True, on_attempt=None) -> dict:
        """Play a verified choice once per reader. The caller owns all state updates."""
        if not isinstance(puzzle_id, str) or not puzzle_id.strip():
            raise ValueError("Missing puzzle ID")
        if type(isolated) is not bool:
            raise ValueError("Expected a boolean isolated flag")
        choice = self._verify_choice(choice)
        puzzle = self._puzzle(choice, puzzle_id)
        board = referee.project(puzzle, [], referee.PERSONAS[0])
        del board["reading"]
        board_hash = news.digest(board)
        plays, audits = [], {}
        for persona in referee.PERSONAS:
            callback = partial(on_attempt, persona) if on_attempt is not None else None
            if isolated:
                record, audit = referee.play(puzzle, self._articles, persona, on_attempt=callback)
            else:
                if persona not in self._prepared:
                    self._prepared[persona] = referee.prepare(self._articles, persona)
                record, audit = self._prepared[persona].play(puzzle, on_attempt=callback)
            if audit["board_hash"] != board_hash:
                raise ValueError("A reader received a different board")
            plays.append(record)
            audits[persona] = audit
        puzzle["plays"] = plays
        validation.validate(puzzle, final=puzzle_id.startswith("final-"))
        return {"puzzle": puzzle, "audits": audits, "metrics": policy.metrics(choice, plays)}


def load(day: str, **kwargs) -> Edition:
    """Load matching, independently verified news and clue files from local storage."""
    from creator import bank

    pack = news.load(day)
    return Edition(pack, bank.load(pack), **kwargs)
