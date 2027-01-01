"""Exercise isolated selection, ledger recovery and reporting on invented news."""

import contextlib
import io
import json
import tempfile
import unittest
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from creator import policy
from engine import delivery, server, transfer, transfer_counts
from engine.edition import Edition
from engine.history import History
from engine.ledger import Ledger
from engine.library import AUDIT, TRAINING
from news.acquire import canonical
from news.edition import digest
from tests.test_engine_edition import _fixture
from tools import benchmark_study as logging
from tools import transfer_study as study

DAYS = transfer_counts.DAYS
T0 = "2027-01-01T10:00:00+05:30"
T1 = "2027-01-01T11:00:00+05:30"
T2 = "2027-01-01T12:00:00+05:30"


def _edition(day):
    pack, bank = _fixture()
    pack.update(date=day, retrieved_at=T2)
    for story in pack["articles"]:
        story["published_date"] = day
    return Edition(pack, bank, layout_limit=2)


def _books(root, inputs):
    return SimpleNamespace(
        days=DAYS,
        code={"digest": digest("code")},
        settings={"layout_seed": 0, "layout_limit": 2, "max_nodes": 50_000},
        data=root / "data",
        identity=lambda days: digest(days),
        edition=lambda day: inputs[day],
        day=lambda day: inputs[day],
        verify_inputs=Mock(),
    )


class TransferTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.docs = self.root / "docs" / "build"
        self.ledger = Ledger(self.root / "benchmarks.json")
        self.inputs = {d: _edition(d) for d in DAYS}
        self.books = _books(self.root, self.inputs)
        self.public = SimpleNamespace(
            data=self.books.data, code=self.books.code, days=(*TRAINING, *AUDIT)
        )
        self.registration = transfer.signed(
            registered_at_ist=T0,
            engine=self.books.code,
            creator={"search": self.books.settings},
            frozen=True,
        )
        state = policy.initial_state()
        state["round"] = 5
        state["counts"]["full_direct"][0] += 12
        state["counts"]["headline_indirect"][1] += 24
        self.training = transfer.signed(kind="training", days=list(TRAINING), frozen_state=state)
        self.variants = transfer_counts.states(state)
        for mod in (study, transfer, transfer_counts):
            self.enterContext(patch.object(mod, "TRIALS", 2))
        for mod, name, value in [
            (study, "DATA", self.books.data),
            (study, "DOCS", self.docs),
            (study.acquire, "CACHE", self.root / "cache"),
            (study.acquire, "stamp", lambda: T1),
            (study.protocol, "_now", lambda: datetime.fromisoformat(T2)),
            (logging, "_ledger", lambda: self.ledger),
            (study.protocol, "verify", lambda: self.registration),
            (study.protocol, "prerequisites", lambda *_args, **_kw: self.training),
            (study, "Library", lambda **opts: self.books if opts else self.public),
            (transfer, "Library", lambda *_args, **_kw: self.books),
            (delivery, "_reference", lambda *_args: self.training),
        ]:
            self.enterContext(patch.object(mod, name, value))
        delivery.write(self.root / "docs" / "experiment.json", canonical(self.registration))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def command(self, name):
        flags = dict.fromkeys(("freeze", "prepare", "select", "write", "check"), False)
        flags[name] = True
        study._run(SimpleNamespace(**flags))

    def events(self):
        rows = []
        self.ledger.check(rows.append)
        return rows

    def test_commit_all_before_play_replay_from_exact_inputs_and_verify_counters(self):
        with patch.object(Edition, "play", side_effect=AssertionError):
            self.command("freeze")
            self.command("freeze")
            self.command("select")
        self.assertIsNone(transfer.publication(self.public))
        original = deepcopy(self.training)
        self.command("write")
        _, saved = transfer.publication(self.public)
        self.assertEqual(len(saved["rows"]), 4)
        self.assertEqual(saved["summary"]["overall"]["pairs"], 4)
        self.assertEqual(saved["summary"]["overall"]["actual_plays"], 12)
        self.assertEqual(saved["rates"]["groups"], policy.rates(original["frozen_state"]))
        with patch.object(Edition, "play", side_effect=AssertionError):
            self.command("write")
        self.command("check")
        self.assertEqual(self.training, original)
        events = self.events()
        self.assertEqual(sum(e["event"] == "study-progress" for e in events), 4)
        self.assertEqual(events[-1]["event"], "verification")
        self.assertEqual(events[-1]["data"]["result"]["summary"], saved["summary"])

    def test_guard_prior_collection_and_changed_selection_before_any_guess(self):
        for found in [study.acquire.CACHE / DAYS[1], self.books.data / "news" / f"{DAYS[0]}.json.gz"]:
            found.mkdir(parents=True)
            with self.assertRaisesRegex(ValueError, "before recording"):
                self.command("freeze")
            found.rmdir()
        self.command("freeze")
        self.command("select")
        with patch.object(Edition, "play", side_effect=AssertionError):
            self.inputs[DAYS[0]].pack["retrieved_at"] = T0
            with self.assertRaisesRegex(ValueError, "before or at"):
                self.command("write")
            self.inputs[DAYS[0]].pack["retrieved_at"] = T2
            path = self.docs / transfer.SCHEDULE
            data = json.loads(path.read_bytes())
            data["decisions"][0]["seal"] = "0" * 64
            del data["digest"]
            path.write_bytes(canonical(transfer.signed(**data)))
            with self.assertRaisesRegex(ValueError, "committed decision"):
                self.command("write")

    def test_interrupted_execution_reuses_only_the_saved_matches_and_checks_without_resume(self):
        self.command("freeze")
        self.command("select")
        play = study._play

        def fail(base, decision, variants):
            if decision["offset"] == 1:
                raise RuntimeError("Interrupted")
            return play(base, decision, variants)

        with patch.object(study, "_play", fail), self.assertRaises(RuntimeError):
            self.command("write")
        self.assertEqual(self.events()[-1]["event"], "study-failed")
        with patch.object(study, "_play", wraps=play) as called:
            self.command("write")
            self.assertEqual(called.call_count, 3)
            called.reset_mock()
            self.command("check")
            self.assertEqual(called.call_count, 4)
        rows = [e["data"]["row"] for e in self.events() if e["event"] == "study-progress"]
        self.assertEqual(rows, transfer.publication(self.public)[1]["rows"])

    def test_reject_altered_summary_and_score_table(self):
        self.command("freeze")
        self.command("select")
        self.command("write")
        _, source = transfer.publication(self.public)
        path = self.docs / transfer.REPORT
        bad = deepcopy(source)
        bad["summary"]["overall"]["arms"]["fixed"]["joint"] += 1
        del bad["digest"]
        path.write_bytes(canonical(transfer.signed(**bad)))
        with self.assertRaisesRegex(ValueError, "score table"):
            transfer.publication(self.public)
        with self.assertRaisesRegex(ValueError, "full transfer replay"):
            self.command("check")
        self.assertEqual(self.events()[-1]["event"], "verification-failed")
        self.assertEqual(self.events()[-1]["data"]["result"]["summary"], source["summary"])

    def test_dashboard_separates_extra_input_from_playable_library(self):
        self.command("freeze")
        self.command("select")
        self.command("write")
        expected = transfer.publication(self.public)[1]
        main = {
            "editions": [{"date": TRAINING[0]}],
            "blocks": [list(TRAINING)],
            "totals": {"articles": 15},
            "answers": 24,
            "variants": 25,
        }
        self.public.list = lambda: main
        self.books.list = lambda: {
            "editions": [{"date": d} for d in DAYS],
            "totals": {"articles": 30},
            "answers": 90,
            "variants": 100,
        }
        store = History(":memory:")
        app = server.App(self.public, store)
        self.addCleanup(app.close)
        self.assertEqual(app.catalogue()["totals"], {"articles": 45})
        self.assertEqual(app.catalogue()["blocks"], main["blocks"])
        self.assertNotIn(DAYS[0], app.library.days)
        self.assertIs(app._news_day(DAYS[0]), self.inputs[DAYS[0]])
        shown = {"experiments": [{"kind": "training"}, {"kind": "audit"}], "files": []}
        with (
            patch.object(server.results, "overview", return_value=shown),
            patch.object(server.studies, "load", return_value=None),
        ):
            self.assertEqual(
                json.loads(app.get("/api/results", {}).body)["transfer"]["summary"], expected["summary"]
            )
            self.assertNotIn("rows", shown["transfer"])
            self.assertIn(expected["digest"].encode(), app.get("/api/results/transfer.json", {}).body)
            shown["experiments"].pop()
            with self.assertRaises(LookupError):
                app.get("/api/results/transfer.json", {})
