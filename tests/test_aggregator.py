"""Tests for the VerdantWatch PFAS aggregator (standard library unittest).

  python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "aggregator"))

import ingest  # noqa: E402
from common import (  # noqa: E402
    canonical_json,
    leaf_hash,
    merkle_proof,
    merkle_root,
    node_hash,
    sha256_hex,
    sort_records,
    verify_proof,
)
import verify as verify_mod  # noqa: E402

HEADER = [
    "Regulating Agency", "Water System Number", "Water System Name", "System Status",
    "Federal Water System Classification", "State Water System Classification",
    "Principal County Served", "Population Served", "Service Connections", "PS Code",
    "Sampling Point Name", "Facility Type", "Facility Status", "Sample Type", "Sample Date",
    "Sample Time", "Analysis Date", "ELAP Cert#", "Lab Name", "Analyte Code", "Analyte Name",
    "Result", "Counting Error", "Units of Measure", "Less Than Reporting Level",
    "Reporting Level", "DLR", "MCL", "Method",
]


def row(**kw) -> list[str]:
    base = {h: "" for h in HEADER}
    base.update({
        "Regulating Agency": "DISTRICT 04 - SAN FRANCISCO",
        "Water System Number": "CA0110010   ",
        "Water System Name": "ZONE 7 WATER AGENCY",
        "PS Code": "CA0110010_005_005",
        "Sampling Point Name": "HOPYARD WELL 06",
        "Facility Type": "WL",
        "Facility Status": "A",
        "Sample Type": "RT",
        "Sample Date": "10-12-2026",
        "Sample Time": "11:45:00",
        "Analysis Date": "10-16-2026",
        "Lab Name": "EUROFINS EATON ANALYTICAL POMONA",
        "Units of Measure": "NG/L     ",
        "Method": "EPA 533   ",
    })
    base.update(kw)
    return [base[h] for h in HEADER]


def make_zip(path: Path, member: str, rows: list[list[str]]) -> None:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter="\t", lineterminator="\n")
    w.writerow(HEADER)
    w.writerows(rows)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(member, buf.getvalue().encode("latin-1"))


class CanonicalTests(unittest.TestCase):
    def test_canonical_is_sorted_compact_utf8(self):
        rec = {"b": "x", "a": None, "c": "Zürich"}
        self.assertEqual(canonical_json(rec), '{"a":null,"b":"x","c":"Zürich"}'.encode("utf-8"))

    def test_key_order_does_not_matter(self):
        self.assertEqual(leaf_hash({"a": 1, "b": 2}), leaf_hash({"b": 2, "a": 1}))

    def test_leaf_and_node_domain_separation(self):
        rec = {"a": "1"}
        self.assertEqual(leaf_hash(rec), hashlib.sha256(b"\x00" + canonical_json(rec)).hexdigest())
        l, r = "11" * 32, "22" * 32
        self.assertEqual(node_hash(l, r), hashlib.sha256(b"\x01" + bytes.fromhex(l) + bytes.fromhex(r)).hexdigest())
        self.assertNotEqual(node_hash(l, r), node_hash(r, l))


class MerkleTests(unittest.TestCase):
    def leaves(self, n):
        return [leaf_hash({"i": i}) for i in range(n)]

    def test_single_leaf_root_is_leaf(self):
        lv = self.leaves(1)
        self.assertEqual(merkle_root(lv), lv[0])
        self.assertEqual(merkle_proof(lv, 0), [])

    def test_two_leaves(self):
        lv = self.leaves(2)
        self.assertEqual(merkle_root(lv), node_hash(lv[0], lv[1]))

    def test_odd_leaf_is_promoted_not_duplicated(self):
        lv = self.leaves(3)
        expected = node_hash(node_hash(lv[0], lv[1]), lv[2])
        self.assertEqual(merkle_root(lv), expected)
        self.assertEqual(merkle_proof(lv, 2), [{"position": "left", "hash": node_hash(lv[0], lv[1])}])

    def test_every_proof_verifies_for_sizes_1_to_40(self):
        for n in range(1, 41):
            lv = self.leaves(n)
            root = merkle_root(lv)
            for i in range(n):
                self.assertTrue(verify_proof(lv[i], merkle_proof(lv, i), root), (n, i))

    def test_tampered_leaf_or_proof_fails(self):
        lv = self.leaves(7)
        root = merkle_root(lv)
        proof = merkle_proof(lv, 3)
        self.assertFalse(verify_proof(self.leaves(8)[7], proof, root))
        bad = [dict(p) for p in proof]
        bad[0]["hash"] = "00" * 32
        self.assertFalse(verify_proof(lv[3], bad, root))
        swapped = [dict(p, position="left" if p["position"] == "right" else "right") for p in proof]
        self.assertFalse(verify_proof(lv[3], swapped, root))

    def test_empty_tree_rejected(self):
        with self.assertRaises(ValueError):
            merkle_root([])


class IngestTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raw = Path(self.tmp.name) / "raw"
        self.raw.mkdir()
        self.out = Path(self.tmp.name) / "snapshots"
        rows = [
            row(**{"Analyte Code": "2806", "Analyte Name": "PERFLUOROCTANOIC ACID (PFOA)", "Result": "4.6000000",
                   "Less Than Reporting Level": "N", "Reporting Level": "2.000000000"}),
            row(**{"Analyte Code": "2805", "Analyte Name": "PERFLUOROCTANE SULFONIC ACID (PFOS)", "Result": "",
                   "Less Than Reporting Level": "Y", "Reporting Level": "2.000000000"}),
            row(**{"Analyte Code": "2820", "Analyte Name": "PERFLUOROOCTANE SULFONIC ACID 6:2 FTS", "Result": "",
                   "Less Than Reporting Level": "Y", "Reporting Level": "5.000000000"}),
            row(**{"Analyte Code": "2801", "Analyte Name": "PERFLUOROBUTANE SULFONIC ACID (PFBS)", "Result": "6.7",
                   "Less Than Reporting Level": "N", "Reporting Level": "0.000000000"}),
            # not PFAS: must be dropped
            row(**{"Analyte Code": "1005", "Analyte Name": "ARSENIC", "Result": "3", "Less Than Reporting Level": "N"}),
            # other system: must be dropped
            row(**{"Water System Number": "CA1910067", "Water System Name": "OTHER", "Analyte Code": "2806",
                   "Analyte Name": "PERFLUOROCTANOIC ACID (PFOA)", "Result": "9", "Less Than Reporting Level": "N"}),
            # repeated natural key with different method: kept as duplicate_index 1
            row(**{"Analyte Code": "2806", "Analyte Name": "PERFLUOROCTANOIC ACID (PFOA)", "Result": "4.6000000",
                   "Less Than Reporting Level": "N", "Reporting Level": "2.000000000", "Method": ""}),
        ]
        make_zip(self.raw / "SDWIS5.zip", "SDWIS5.tab", rows)

    def tearDown(self):
        self.tmp.cleanup()

    def run_ingest(self):
        ingest.main(["--offline", "--raw-dir", str(self.raw), "--out-root", str(self.out),
                     "--snapshot-date", "2027-01-01", "--sample-size", "3"])
        return self.out / "2027-01-01"

    def test_normalization(self):
        snap = self.run_ingest()
        recs = json.loads((snap / "pfas_normalized.json").read_text())
        self.assertEqual(len(recs), 5)
        by = {(r["analyte"], r["duplicate_index"]): r for r in recs}
        pfoa = by[("PFOA", 0)] if by[("PFOA", 0)]["method"] == "EPA 533" else by[("PFOA", 1)]
        self.assertEqual(pfoa["result"], "4.6")
        self.assertEqual(pfoa["qualifier"], "=")
        self.assertEqual(pfoa["units"], "ng/L")
        self.assertEqual(pfoa["sample_date"], "2026-10-12")
        self.assertEqual(pfoa["system_id"], "CA0110010")
        self.assertEqual(pfoa["reporting_limit"], "2")
        pfos = by[("PFOS", 0)]
        self.assertIsNone(pfos["result"])  # non-detect is null, never zero
        self.assertEqual(pfos["qualifier"], "<")
        self.assertIn(("6:2 FTS", 0), by)
        self.assertIsNone(by[("PFBS", 0)]["reporting_limit"])  # source 0 means not recorded
        self.assertEqual(sorted(r["duplicate_index"] for r in recs if r["analyte"] == "PFOA"), [0, 1])
        self.assertEqual(len({r["record_id"] for r in recs}), 5)

    def test_manifest_and_verify(self):
        snap = self.run_ingest()
        manifest = json.loads((snap / "manifest.json").read_text())
        self.assertEqual(manifest["record_count"], 5)
        self.assertEqual(manifest["sources"][0]["url"], ingest.SOURCES["SDWIS5"]["url"])
        self.assertEqual(manifest["sources"][0]["zip_sha256"], hashlib.sha256((self.raw / "SDWIS5.zip").read_bytes()).hexdigest())
        self.assertTrue(verify_mod.verify_snapshot(snap))
        # deterministic: re-running gives the same root
        root1 = manifest["merkle_root"]
        manifest2 = json.loads((self.run_ingest() / "manifest.json").read_text())
        self.assertEqual(root1, manifest2["merkle_root"])

    def test_changed_record_changes_root_and_fails_verification(self):
        snap = self.run_ingest()
        path = snap / "pfas_normalized.json"
        recs = json.loads(path.read_text())
        target = next(r for r in recs if r["analyte"] == "PFOA" and r["method"] == "EPA 533")
        target["result"] = "0.1"
        path.write_text(json.dumps(recs))
        self.assertFalse(verify_mod.verify_snapshot(snap))

    def test_record_proof_roundtrip(self):
        snap = self.run_ingest()
        import merkle
        merkle.build(snap)
        recs = sort_records(json.loads((snap / "pfas_normalized.json").read_text()))
        rid = recs[2]["record_id"]
        self.assertTrue(verify_mod.verify_record(snap, rid))
        bundle = merkle.proof_bundle(snap, rid)
        self.assertTrue(verify_mod.verify_bundle(bundle, None))
        bundle["record"]["result"] = "999"
        self.assertFalse(verify_mod.verify_bundle(bundle, None))


class AnchoredSnapshotTests(unittest.TestCase):
    def test_ingest_does_not_overwrite_anchored_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            snap = Path(tmp) / "2027-01-01"
            snap.mkdir()
            path = snap / "manifest.json"
            original = json.dumps({"anchor": {"tx_hash": "ab" * 32}})
            path.write_text(original)
            with self.assertRaises(SystemExit):
                ingest.write_snapshot([], snap, [], 3)
            with self.assertRaises(SystemExit):
                ingest.main(["--offline", "--raw-dir", tmp, "--out-root", tmp, "--snapshot-date", "2027-01-01"])
            self.assertEqual(path.read_text(), original)
            self.assertEqual([p.name for p in snap.iterdir()], ["manifest.json"])


class CommittedSnapshotTests(unittest.TestCase):
    """If the committed 2027-01-01 snapshot has been regenerated locally, check it."""

    def test_committed_manifest_matches_local_full_snapshot_if_present(self):
        snap = REPO / "data" / "snapshots" / "2027-01-01"
        if not (snap / "pfas_normalized.json").exists():
            self.skipTest("full snapshot not regenerated locally")
        self.assertTrue(verify_mod.verify_snapshot(snap))
        manifest = json.loads((snap / "manifest.json").read_text())
        sample = snap / "pfas_sample.csv"
        self.assertEqual(hashlib.sha256(sample.read_bytes()).hexdigest(), manifest["files"]["pfas_sample.csv"]["sha256"])


if __name__ == "__main__":
    unittest.main()
