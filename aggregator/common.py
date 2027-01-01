"""Shared helpers for the VerdantWatch PFAS aggregator.

Canonical JSON, record hashing and the Merkle tree live here so that
ingest.py, merkle.py and verify.py all use exactly one definition.

Hash scheme (schema "vw-pfas-merkle-v1"):
  canonical(record) = JSON with sorted keys, no whitespace, UTF-8, non-ASCII kept
  leaf  = SHA-256(0x00 || canonical(record))
  node  = SHA-256(0x01 || left || right)
  odd node at the end of a level is promoted unchanged to the next level.
The 0x00 / 0x01 prefixes separate leaves from internal nodes (second-preimage
protection). The same rules are re-implemented in dashboard/verify.js.
"""
from __future__ import annotations

import hashlib
import json
from typing import Iterable

SCHEMA = "vw-pfas-merkle-v1"

# Fields that make up a normalized record, in the order written to CSV.
RECORD_FIELDS = [
    "record_id",
    "source_dataset",
    "source_file",
    "system_id",
    "system_name",
    "source_id",
    "source_name",
    "facility_type",
    "facility_status",
    "sample_date",
    "sample_time",
    "analysis_date",
    "analyte_code",
    "analyte",
    "analyte_name",
    "qualifier",
    "result",
    "units",
    "reporting_limit",
    "method",
    "lab_name",
    "duplicate_index",
    "source_url",
]


def canonical_json(record: dict) -> bytes:
    """Deterministic JSON encoding of a record (sorted keys, compact, UTF-8)."""
    return json.dumps(
        record, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def leaf_hash(record: dict) -> str:
    return sha256_hex(b"\x00" + canonical_json(record))


def node_hash(left: str, right: str) -> str:
    return sha256_hex(b"\x01" + bytes.fromhex(left) + bytes.fromhex(right))


def sort_records(records: Iterable[dict]) -> list[dict]:
    """Deterministic leaf order: by record_id, then by leaf hash."""
    return sorted(records, key=lambda r: (r["record_id"], leaf_hash(r)))


def merkle_levels(leaves: list[str]) -> list[list[str]]:
    """Return every level of the tree, leaves first, root level last."""
    if not leaves:
        raise ValueError("cannot build a Merkle tree with no leaves")
    levels = [list(leaves)]
    while len(levels[-1]) > 1:
        cur = levels[-1]
        nxt = []
        for i in range(0, len(cur), 2):
            if i + 1 < len(cur):
                nxt.append(node_hash(cur[i], cur[i + 1]))
            else:
                nxt.append(cur[i])  # promote odd node unchanged
        levels.append(nxt)
    return levels


def merkle_root(leaves: list[str]) -> str:
    return merkle_levels(leaves)[-1][0]


def merkle_proof(leaves: list[str], index: int) -> list[dict]:
    """Inclusion proof for leaves[index]: sibling hashes from leaf to root.

    Each step is {"position": "left"|"right", "hash": <sibling hex>}.
    A promoted odd node has no sibling at that level and adds no step.
    """
    if index < 0 or index >= len(leaves):
        raise IndexError("leaf index out of range")
    proof = []
    levels = merkle_levels(leaves)
    idx = index
    for level in levels[:-1]:
        if idx % 2 == 0:
            if idx + 1 < len(level):
                proof.append({"position": "right", "hash": level[idx + 1]})
        else:
            proof.append({"position": "left", "hash": level[idx - 1]})
        idx //= 2
    return proof


def verify_proof(leaf: str, proof: list[dict], root: str) -> bool:
    h = leaf
    for step in proof:
        if step["position"] == "left":
            h = node_hash(step["hash"], h)
        elif step["position"] == "right":
            h = node_hash(h, step["hash"])
        else:
            return False
    return h == root
