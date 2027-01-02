#!/usr/bin/env python3
"""Verify a snapshot, or one record's inclusion proof.

  # Recompute every leaf and the Merkle root and compare with manifest.json
  python3 aggregator/verify.py data/snapshots/2027-01-01

  # Check one proof bundle (from: merkle.py <dir> --proof <record_id>)
  python3 aggregator/verify.py --bundle proof.json [--root <expected root>]

  # Check a record against the snapshot's proofs.json
  python3 aggregator/verify.py data/snapshots/2027-01-01 --record <record_id>

Exit code 0 means verified, 1 means a mismatch.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import leaf_hash, merkle_root, sort_records, verify_proof  # noqa: E402


def verify_snapshot(snap_dir: Path) -> bool:
    records = json.loads((snap_dir / "pfas_normalized.json").read_text(encoding="utf-8"))
    manifest = json.loads((snap_dir / "manifest.json").read_text(encoding="utf-8"))
    records = sort_records(records)
    root = merkle_root([leaf_hash(r) for r in records])
    ok = root == manifest["merkle_root"] and len(records) == manifest["record_count"]
    print(json.dumps({
        "snapshot": str(snap_dir),
        "records": len(records),
        "recomputed_root": root,
        "manifest_root": manifest["merkle_root"],
        "verified": ok,
    }, indent=2))
    return ok


def verify_bundle(bundle: dict, expected_root: str | None) -> bool:
    leaf = leaf_hash(bundle["record"])
    root = expected_root or bundle["merkle_root"]
    leaf_ok = leaf == bundle["leaf"]
    proof_ok = verify_proof(leaf, bundle["proof"], root)
    ok = leaf_ok and proof_ok
    print(json.dumps({
        "record_id": bundle["record"].get("record_id"),
        "recomputed_leaf": leaf,
        "leaf_matches": leaf_ok,
        "root_checked": root,
        "proof_valid": proof_ok,
        "verified": ok,
    }, indent=2))
    return ok


def verify_record(snap_dir: Path, record_id: str) -> bool:
    records = sort_records(json.loads((snap_dir / "pfas_normalized.json").read_text(encoding="utf-8")))
    manifest = json.loads((snap_dir / "manifest.json").read_text(encoding="utf-8"))
    proofs = json.loads((snap_dir / "proofs.json").read_text(encoding="utf-8"))
    for r in records:
        if r["record_id"] == record_id:
            p = proofs["proofs"][record_id]
            return verify_bundle({"record": r, "leaf": p["leaf"], "proof": p["proof"], "merkle_root": manifest["merkle_root"]}, manifest["merkle_root"])
    print(f"record_id not found: {record_id}")
    return False


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("snapshot_dir", nargs="?")
    ap.add_argument("--bundle")
    ap.add_argument("--record")
    ap.add_argument("--root", help="expected Merkle root (for example the root read back from Cardano)")
    args = ap.parse_args(argv)
    if args.bundle:
        ok = verify_bundle(json.loads(Path(args.bundle).read_text(encoding="utf-8")), args.root)
    elif args.snapshot_dir and args.record:
        ok = verify_record(Path(args.snapshot_dir), args.record)
    elif args.snapshot_dir:
        ok = verify_snapshot(Path(args.snapshot_dir))
    else:
        ap.error("give a snapshot directory or --bundle")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
