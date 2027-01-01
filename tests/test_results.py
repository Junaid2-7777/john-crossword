"""Public results use invented articles, in-memory journals and a temporary release tree."""

import contextlib
import io
import json
import tempfile
import unittest
import zipfile
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from engine import brief, delivery, followup, formal, jobs, proof, results
from engine.edition import Edition
from engine.history import History
from engine.library import ASSUMED_SEND, AUDIT, DEVELOPMENT, TRAINING, final_dates
from news.edition import digest
from tests.test_engine_edition import _fixture
from tools import protocol


def _book(day):
    pack, bank = _fixture()
    pack["date"] = day
    for article in pack["articles"]:
        article["published_date"] = day
    del pack["digest"], bank["digest"]
    pack["digest"] = digest(pack)
    bank["edition_digest"] = pack["digest"]
    bank["digest"] = digest(bank)
    return Edition(pack, bank)


def _wire(puzzle):
    return {
        "status": "PASS",
        "puzzle_id": puzzle["puzzle_id"],
        "puzzle_digest": digest(puzzle),
        "checker_digest": proof._ORIGINAL,
    }


def _run(store, report):
    kind, days = report["kind"], report["days"]
    config = {"kind": kind, "days": days, "budget": "full", "trials": 1, "seed": 0, "sample_size": None}
    if kind != "training":
        config["training_digest"] = report["training_digest"]
    if kind == "finals":
        config["send_date"] = report["send_date"]
    store.create(kind, config, digest(days), len(days))
    store.manifest(kind, report["manifests"])
    for row in report["rounds"]:
        store.add(kind, row, 0)
    store.finish(kind, elapsed=0, summary=report["summary"], report=report)
    return jobs.bundle(store, kind, "ref-" + kind)


def _fixtures():
    # Use the release date labels on synthetic fixtures, never a disk-backed Library.
    final = final_dates(ASSUMED_SEND)
    books = {d: _book(d) for d in (*DEVELOPMENT[:5], *TRAINING, *AUDIT, *final)}
    library = SimpleNamespace(
        verify_inputs=Mock(),
        edition=lambda d, budget: books[d],
        identity=digest,
        settings={"layout_limit": 256},
        blocks=[list(DEVELOPMENT[:5])],
    )
    play = Edition.play

    def in_process(self, *args, **kwargs):
        return play(self, *args, **{**kwargs, "isolated": False})

    with (
        patch.object(Edition, "play", in_process),
        patch.object(proof, "wire_check", side_effect=_wire),
        contextlib.closing(History(":memory:")) as journal,
    ):
        config = jobs.configure({"kind": "suite", "trials": 2}, library)
        journal.create("suite", config, digest(config["days"]), jobs.count(config))
        jobs.Session(library, journal, "suite").execute()
        packages = [jobs.bundle(journal, "suite", "ref-practice-full-2")]
        training = formal.train([books[d] for d in TRAINING])
        audit = followup.run(training, [books[d] for d in AUDIT])
        finals = formal.finals(training, [books[d] for d in final], send_date=ASSUMED_SEND)
        proofs = {}
        for report in (training, audit, finals):
            packages.append(_run(journal, report))
            proofs[report["kind"]] = proof.verify_sources(
                report,
                library,
                training=None if report is training else training,
                replay=True,
                recompile=True,
                check_wire=True,
            )
    day = final[-1]
    manifest = finals["manifests"][day]
    check = {
        "date": day,
        "reason": "eligible",
        "checked_at": day + "T04:33:00+05:30",
        "articles": len(manifest["article_ids"]),
        "index_count": 12,
        "index_hash": "7" * 64,
        "pool_digest": manifest["pool_digest"],
    }
    outputs = delivery.small_files(training, finals)
    frozen = protocol._as_record({"status": "frozen_before_collection", "frozen": True})
    decision = protocol._as_record(protocol._window([check]))
    key = brief.source(frozen["digest"], decision["digest"], proofs)
    outputs[brief.PAGE] = f"%PDF-1.7\n/Subject ({brief.subject(key)})\n%%EOF\n".encode("ascii")
    return packages, proofs, protocol._window([check]), outputs


class PublicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packages, cls.proofs, cls.date, cls.outputs = _fixtures()

    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.library = SimpleNamespace(data=root / "data", identity=digest)
        self.assets = self.library.data / "results"
        self.submission = root / "submission"
        self.lock = root / "docs" / "experiment.json"
        self.decision = root / "docs" / "build" / "date_decision.json"
        self.store = self.enterContext(contextlib.closing(History(":memory:")))
        self.refs = []
        for package in self.packages:
            self.store.install(package)
            meta = package["meta"]
            self.refs.append(
                {
                    "id": meta["id"],
                    "days": meta["config"]["days"],
                    "identity": meta["identity"],
                    "digest": package["digest"],
                }
            )
        self.index = self.assets / "index.json"
        delivery.write(self.index, delivery.pretty({"runs": self.refs}))
        for kind, record in self.proofs.items():
            delivery.write(self.assets / f"proof-{kind}.json", delivery.pretty(record))
        for name, data in self.outputs.items():
            delivery.write(self.submission / name, data)
        frozen = {"status": "frozen_before_collection", "frozen": True}
        delivery.write(self.lock, delivery.pretty(protocol._as_record(frozen)))
        delivery.write(self.decision, delivery.pretty(protocol._as_record(self.date)))
        self.expected = brief.source(digest(frozen), digest(self.date), self.proofs)
        self.stamp = self.decision.parent / brief.RECEIPT
        delivery.write(
            self.stamp, delivery.pretty(brief.receipt(self.outputs[brief.PAGE], self.expected))
        )
        self.enterContext(patch.object(Edition, "play", side_effect=AssertionError("replay")))
        self.enterContext(
            patch.object(proof, "wire_check", side_effect=AssertionError("new wire check"))
        )
        self.enterContext(
            patch.object(proof, "verify_sources", side_effect=AssertionError("verification"))
        )
        self.enterContext(patch.object(jobs, "resolve", side_effect=AssertionError("resolution")))

    def overview(self):
        return results.overview(self.library, self.store)

    def get(self, name):
        return results.download(self.library, self.store, name)

    def test_all_saved_rows_are_headers_and_no_local_run_appears(self):
        self.store.create("private-run", {"kind": "suite"}, "private", 1)
        before = self.store.db.total_changes
        overview = self.overview()
        self.assertEqual(self.store.db.total_changes, before)
        self.assertEqual(set(overview), {"files", "experiments"})
        self.assertEqual(len(overview["experiments"]), 4)
        self.assertEqual(
            overview["files"],
            [
                "one-page.pdf",
                "submission.zip",
                "experiment.json",
                "date_decision.json",
                "proof-training.json",
                "proof-audit.json",
                "proof-finals.json",
                brief.RECEIPT,
            ],
        )
        text = json.dumps(overview)
        for secret in ("private-run", "cedar penalty", '"grid"', '"words"', '"report"', '"manifests"'):
            self.assertNotIn(secret, text)
        for row in overview["experiments"]:
            kind = row["kind"]
            self.assertEqual(
                set(row),
                {
                    "id",
                    "kind",
                    "config",
                    "total",
                    "identity",
                    "plays",
                    "attempts",
                    "articles",
                    "summary",
                    "rows",
                    "receipt",
                    "send_date",
                }
                | (set() if kind == "suite" else {"target_forecast"}),
            )
            self.assertEqual(row["articles"], 8 * len(row["config"]["days"]))
            self.assertEqual(row["send_date"], ASSUMED_SEND if kind == "finals" else None)
            if kind == "suite":
                self.assertEqual(row["rows"], [])
                self.assertIsNone(row["receipt"])
                continue
            forecast = row["target_forecast"]
            positions = {"training": [2, 3, 4, 5], "audit": [1, 2], "finals": [1, 2, 3]}[kind]
            self.assertEqual([d["position"] for d in forecast["dates"]], positions)
            self.assertEqual(forecast["plays"], len(positions) * 3)
            self.assertEqual(forecast["in_band"], sum(row["rows"][p - 1]["in_band"] for p in positions))
            self.assertEqual(row["rows"], self.store.page(row["id"])["items"])
            self.assertEqual(
                row["receipt"],
                {
                    field: self.proofs[kind][field]
                    for field in ("digest", "wire_checks", "replayed_plays", "attempts")
                },
            )

    def test_only_five_exact_files_in_reproducible_zip(self):
        (self.submission / "extra.txt").write_text("PRIVATE", encoding="utf8")
        data, mime = self.get("submission.zip")
        self.assertEqual(mime, "application/zip")
        self.assertEqual(self.get("submission.zip")[0], data)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            self.assertEqual(len(archive.namelist()), 5)
            self.assertEqual({k: archive.read(k) for k in archive.namelist()}, self.outputs)
            self.assertTrue(all(i.date_time == (1980, 1, 1, 0, 0, 0) for i in archive.infolist()))
        self.assertEqual(self.get("one-page.pdf"), (self.outputs["one-page.pdf"], "application/pdf"))
        for path in (self.lock, self.decision, self.assets / "proof-finals.json", self.stamp):
            self.assertEqual(self.get(path.name), (path.read_bytes(), "application/json; charset=utf-8"))

    def test_no_download_by_alias_or_traversal(self):
        with patch.object(jobs, "references", side_effect=AssertionError("not allowed")):
            for name in (
                "",
                None,
                ["one-page.pdf"],
                "ONE-PAGE.PDF",
                "C:/one-page.pdf",
                "../one-page.pdf",
                r"docs\experiment.json",
                "%2e%2e%2fexperiment.json",
                "one-page.pdf\0",
                "index.json",
                "proof-other.json",
                "final-1.json",
                "improvement.md",
            ):
                with self.subTest(name=name), self.assertRaises(LookupError):
                    self.get(name)

    def test_unpublished_stale_or_incomplete_assets_do_not_qualify(self):
        self.refs[-1]["digest"] = "0" * 64
        self.index.write_bytes(delivery.pretty({"runs": self.refs}))
        with self.store.db:
            self.store.db.execute("UPDATE runs SET status='running' WHERE id='ref-audit'")
        overview = self.overview()
        self.assertEqual({e["kind"] for e in overview["experiments"]}, {"suite", "training"})
        self.assertEqual(overview["files"], ["experiment.json", "proof-training.json"])
        for name in ("one-page.pdf", "submission.zip", "date_decision.json", "proof-finals.json"):
            with self.subTest(name=name), self.assertRaises(LookupError):
                self.get(name)
        self.library.identity = lambda days: "another build"
        self.assertEqual(self.overview()["experiments"], [])

    def test_each_saved_proof_must_cover_all_replays_and_matching_puzzles(self):
        for kind, receipt in self.proofs.items():
            target = self.assets / f"proof-{kind}.json"
            target.unlink()
            with self.assertRaises(LookupError):
                self.get("submission.zip")
            target.write_bytes(delivery.pretty(receipt))
        target = self.assets / "proof-training.json"
        for field, value in (
            ("report_digest", "e" * 64),
            ("replay", False),
            ("recompile", False),
            ("attempts", 0),
            ("wire_checks", 9),
            ("replayed_plays", 27),
            ("receipts", []),
        ):
            record = {k: v for k, v in self.proofs["training"].items() if k != "digest"}
            record[field] = value
            target.write_bytes(delivery.pretty(protocol._as_record(record)))
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.get(target.name)
        record = deepcopy(self.proofs["training"])
        record.pop("digest")
        record["receipts"][1]["wire"]["status"] = "FAIL"
        target.write_bytes(delivery.pretty(protocol._as_record(record)))
        result = self.overview()
        self.assertNotIn(target.name, result["files"])
        self.assertNotIn("submission.zip", result["files"])
        training = next(r for r in result["experiments"] if r["kind"] == "training")
        self.assertIsNone(training["receipt"])
        self.assertNotIn("target_forecast", training)
        with self.assertRaises(ValueError):
            self.get("submission.zip")

    def test_only_frozen_unmodified_protocol_and_locked_date(self):
        initial = self.lock.read_bytes()
        self.lock.write_bytes(b'{"status":"planning_only","frozen":false}')
        self.assertNotIn(self.lock.name, self.overview()["files"])
        with self.assertRaises(LookupError):
            self.get(self.lock.name)
        self.lock.write_bytes(b'{"frozen":true,"status":"frozen_before_collection","digest":"bad"}')
        with self.assertRaises(ValueError):
            self.get(self.lock.name)
        with self.assertRaises(ValueError):
            self.get("submission.zip")
        self.lock.write_bytes(initial)
        for key, value in (("pool_digest", "4" * 64), ("checked_at", "2027-01-02T03:40:10+05:30")):
            data = deepcopy(self.date)
            data["attempts"][0][key] = value
            self.decision.write_bytes(delivery.pretty(protocol._as_record(data)))
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.get("submission.zip")
        self.assertNotIn("date_decision.json", self.overview()["files"])
        self.decision.unlink()
        with self.assertRaises(LookupError):
            self.get("submission.zip")

    def test_both_page_and_zip_are_bound_to_verified_evidence(self):
        page = self.submission / brief.PAGE
        stamp = self.expected["experiment"]
        identity = brief.verify(self.submission.parent, stamp, self.proofs)
        self.assertEqual(identity, json.loads(self.stamp.read_bytes())["sha256"])
        self.lock.unlink()
        for name in (brief.PAGE, brief.RECEIPT, "submission.zip"):
            with self.assertRaises(LookupError):
                self.get(name)
        resealed = {"status": "frozen_before_collection", "frozen": True, "version": 45}
        self.lock.write_bytes(delivery.pretty(protocol._as_record(resealed)))
        self.assertNotIn("submission.zip", self.overview()["files"])
        with self.assertRaises(ValueError):
            self.get("submission.zip")
        resealed.pop("version")
        self.lock.write_bytes(delivery.pretty(protocol._as_record(resealed)))
        for other in (
            b"%PDF-1.7\n% rehearsal\n%%EOF\n",
            self.outputs[brief.PAGE].replace(b"%%EOF", b"% changed\n%%EOF"),
        ):
            page.write_bytes(other)
            with self.assertRaises(ValueError):
                brief.verify(self.submission.parent, stamp, self.proofs)
            with self.assertRaises(ValueError):
                self.get("submission.zip")
        page.write_bytes(self.outputs[brief.PAGE])
        self.stamp.unlink()
        self.assertNotIn(brief.PAGE, self.overview()["files"])
        with self.assertRaises(LookupError):
            self.get("submission.zip")

    def test_changed_or_missing_members_prevent_download(self):
        for name, content in self.outputs.items():
            path = self.submission / name
            path.write_bytes(content + b"changed")
            self.assertNotIn("submission.zip", self.overview()["files"])
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.get("submission.zip")
            path.unlink()
            with self.assertRaises(LookupError):
                self.get("submission.zip")
            path.write_bytes(content)

    def test_redirected_file_is_never_read_even_if_the_target_looks_valid(self):
        # Simulate a directory junction on hosts without symlink creation privileges.
        original = Path.resolve
        page = self.submission / "one-page.pdf"

        def resolve(path):
            if path.name == page.name:
                return original(page).parent / "another.pdf"
            return original(path)

        with patch.object(Path, "resolve", resolve):
            names = self.overview()["files"]
            self.assertNotIn(page.name, names)
            self.assertNotIn("submission.zip", names)
            with self.assertRaises(ValueError):
                self.get(page.name)

    def test_conditional_send_requires_both_checks_and_the_corresponding_final_day(self):
        unavailable = {
            "date": protocol.WINDOW["primary_date"],
            "reason": "no_index",
            "index_count": 0,
            "articles": 0,
            "index_hash": None,
            "pool_digest": None,
        }
        attempts = [
            {**unavailable, "checked_at": unavailable["date"] + "T" + time + "+05:30"}
            for time in ("04:30:00", "04:50:00")
        ]
        decision = protocol._window(attempts)
        report = {
            "send_date": protocol.EARLIER_SEND,
            "days": list(final_dates(protocol.EARLIER_SEND)),
        }
        results._locked_date(protocol._as_record(decision), report)
        with self.assertRaises(ValueError):
            results._locked_date(protocol._as_record({**decision, "attempts": attempts[:1]}), report)
        self.decision.write_bytes(delivery.pretty(protocol._as_record(decision)))
        with self.assertRaises(ValueError):
            self.get("submission.zip")

    def test_corrupt_headers_cannot_leak_extra_fields_or_hide_other_receipts(self):
        read_page = self.store.page

        def damaged(key):
            page = read_page(key)
            if key == "ref-audit":
                page["items"][0]["unexpected"] = "PRIVATE"
            return page

        with patch.object(self.store, "page", side_effect=damaged):
            info = self.overview()
            self.assertNotIn("PRIVATE", json.dumps(info))
            self.assertNotIn("proof-audit.json", info["files"])
            self.assertIn("proof-finals.json", info["files"])
            self.assertNotIn("submission.zip", info["files"])
            with self.assertRaises(ValueError):
                self.get("proof-audit.json")
            self.assertEqual(
                self.get("proof-training.json")[0], delivery.pretty(self.proofs["training"])
            )
