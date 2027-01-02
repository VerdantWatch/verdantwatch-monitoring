#!/usr/bin/env python3
"""Build the Merkle manifest and inclusion proofs for a normalized snapshot.

  python3 aggregator/merkle.py data/snapshots/2027-01-01
  python3 aggregator/merkle.py data/snapshots/2027-01-01 --proof <record_id>

Reads pfas_normalized.json, recomputes every leaf hash and the root, checks
them against manifest.json, and writes proofs.json (one inclusion proof per
record). With --proof it prints a single proof bundle that verify.py accepts.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SCHEMA, leaf_hash, merkle_proof, merkle_root, sort_records  # noqa: E402


def load_snapshot(snap_dir: Path) -> tuple[list[dict], dict]:
    records = json.loads((snap_dir / "pfas_normalized.json").read_text(encoding="utf-8"))
    manifest = json.loads((snap_dir / "manifest.json").read_text(encoding="utf-8"))
    return sort_records(records), manifest


def build(snap_dir: Path) -> dict:
    records, manifest = load_snapshot(snap_dir)
    if manifest.get("schema") != SCHEMA:
        raise SystemExit(f"manifest schema {manifest.get('schema')!r} != {SCHEMA!r}")
    leaves = [leaf_hash(r) for r in records]
    root = merkle_root(leaves)
    if root != manifest["merkle_root"] or len(records) != manifest["record_count"]:
        raise SystemExit("manifest does not match the normalized records")
    proofs = {
        r["record_id"]: {"index": i, "leaf": leaves[i], "proof": merkle_proof(leaves, i)}
        for i, r in enumerate(records)
    }
    out = {"schema": SCHEMA, "merkle_root": root, "record_count": len(records), "proofs": proofs}
    (snap_dir / "proofs.json").write_text(json.dumps(out, separators=(",", ":")) + "\n", encoding="utf-8")
    return out


def proof_bundle(snap_dir: Path, record_id: str) -> dict:
    records, manifest = load_snapshot(snap_dir)
    leaves = [leaf_hash(r) for r in records]
    for i, r in enumerate(records):
        if r["record_id"] == record_id:
            return {
                "schema": SCHEMA,
                "record": r,
                "index": i,
                "leaf": leaves[i],
                "proof": merkle_proof(leaves, i),
                "merkle_root": merkle_root(leaves),
                "record_count": len(records),
            }
    raise SystemExit(f"record_id not found: {record_id}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("snapshot_dir")
    ap.add_argument("--proof", help="record_id to export as a standalone proof bundle")
    args = ap.parse_args(argv)
    snap = Path(args.snapshot_dir)
    if args.proof:
        print(json.dumps(proof_bundle(snap, args.proof), indent=2, ensure_ascii=False))
        return 0
    out = build(snap)
    print(json.dumps({"merkle_root": out["merkle_root"], "record_count": out["record_count"], "proofs": str(snap / "proofs.json")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
