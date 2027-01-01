"""Cross-check the append-only record against the portable files available to a reviewer."""

from __future__ import annotations

import gzip
import json
from collections import defaultdict
from hashlib import sha256
from itertools import islice

from engine import history, jobs, rate_scores, recording, transfer
from news.acquire import canonical
from news.edition import digest
from tools import order_table

# These describe the schedule or the PDF, not experimental results.
_DESIGN = {"date_decision.json", transfer.FREEZE, "report_receipt.json"}


class Coverage:
    """Collect tiny batch fingerprints under the ledger lock. Read the archives after release."""

    def __init__(self, library):
        self.library = library
        self.docs = library.data.parent / "docs" / "build"
        self.runs = {}
        self.batches = defaultdict(list)
        self.completed = {}
        self.reports = set()
        self.originals = set()
        self.rates = {}
        self.orders = {}
        self.transfers = defaultdict(list)
        self.proofs = {}

    def visit(self, item):
        event = item["event"]
        data = item["data"]
        if event == "run":
            self.runs[data["run"]] = data
        elif event == "rounds":
            self.batches[data["run"]].append(
                (len(data["rows"]), digest(data["rows"]), data["source_digest"])
            )
        elif event == "state" and data["status"] == "completed":
            self.completed[data["run"]] = {
                k: digest(data[k]) for k in ("through", "plays", "attempts", "summary")
            }
        elif event in {"evidence", "study"}:
            if data.get("report_digest"):
                self.reports.add(data["report_digest"])
            source = data.get("source")
            if isinstance(source, dict) and source.get("path") and source.get("sha256"):
                self.originals.add((source["path"], source["sha256"]))
        elif event == "study-progress" and data.get("mode") == "write":
            if data.get("tool") in {"rate_study", "order_study"}:
                target = self.rates if data["tool"] == "rate_study" else self.orders
                stamp = target.setdefault(data["token"], sha256())
                for row in data["rows"]:
                    stamp.update(canonical(row) + b"\n")
            elif data.get("tool") == "transfer_study":
                self.transfers[data["token"]].append(digest(data["row"]))
        elif event == "verification" and data.get("status") == "passed":
            tool = data.get("tool", "")
            if tool in {"prove_training", "prove_audit", "prove_finals"}:
                for evidence in data["completed"]:
                    self.proofs[evidence["digest"]] = evidence

    def _run(self, name):
        package = jobs.read_bundle(self.library, name)
        meta = package["meta"]
        expected = {k: meta[k] for k in ("created", "identity", "kind", "config", "total")}
        local = name.removeprefix("ref-")
        expected["journal_id"] = local if meta["kind"] == "suite" else "official-" + local
        uid = recording.execution_id({**meta, "id": expected["journal_id"]})
        if uid not in self.completed or any(self.runs[uid].get(k) != v for k, v in expected.items()):
            raise ValueError(f"Missing original completed execution for {name}")
        for key, fingerprint in self.completed[uid].items():
            if digest(meta["done" if key == "through" else key]) != fingerprint:
                raise ValueError(f"Archived {key} differs from the recorded result for {name}")
        headers = history.reference_headers(package)
        for count, values, source in self.batches[uid]:
            rows = list(islice(headers, count))
            fingerprints = b"".join(bytes.fromhex(h["digest"]) for h in rows)
            if (
                len(rows) != count
                or digest([recording.round_values(h) for h in rows]) != values
                or sha256(fingerprints).hexdigest() != source
            ):
                raise ValueError(f"Archived scores or source fingerprints differ for {name}")
        if next(headers, None) is not None:
            raise ValueError(f"Missing recorded rows for {name}")
        if meta["kind"] in {"training", "audit", "finals"}:
            path = self.library.data / "results" / f"proof-{meta['kind']}.json"
            receipt = json.loads(path.read_bytes())
            proof = self.proofs.get(receipt["digest"])
            if (
                not proof
                or receipt["report_digest"] != package["report"]["digest"]
                or any(receipt[k] != value for k, value in proof.items())
                or digest({k: v for k, v in receipt.items() if k != "digest"}) != receipt["digest"]
            ):
                raise ValueError(f"Missing or different recorded proof for {name}")
        return meta["done"]

    def _report(self, path):
        raw = path.read_bytes().replace(b"\r\n", b"\n")
        record = json.loads(raw)
        if (
            digest(record) not in self.reports
            and ("docs/build/" + path.name, sha256(raw).hexdigest()) not in self.originals
        ):
            raise ValueError(f"No original benchmark record matches {path.name}")
        if path.name in (rate_scores.REPORT, order_table.REPORT):
            name, filename, measurements = (
                ("Rate-study", rate_scores.TABLE, self.rates)
                if path.name == rate_scores.REPORT
                else ("Order-study", order_table.TABLE, self.orders)
            )
            table = sha256()
            with gzip.open(self.docs / filename, "rb") as stream:
                for line in stream:
                    table.update(line)
            if table.hexdigest() != record["table_digest"] or not any(
                stamp.digest() == table.digest() for stamp in measurements.values()
            ):
                raise ValueError(f"{name} scores differ from the recorded checkpoints")
        if path.name == transfer.REPORT:
            rows = [digest(row) for row in record["rows"]]
            if not rows or rows not in self.transfers.values():
                raise ValueError("Extra-date scores differ from the recorded checkpoints")

    def finish(self):
        refs = jobs.references(self.library)
        if not refs:
            raise ValueError("No published reference archives")
        rows = {name: self._run(name) for name in sorted(refs)}
        reports = [p for p in sorted(self.docs.glob("*.json")) if p.name not in _DESIGN]
        for path in reports:
            self._report(path)
        return {"archives": rows, "reports": [p.name for p in reports]}
