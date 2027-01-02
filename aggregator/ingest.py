#!/usr/bin/env python3
"""Ingest public California PFAS drinking-water lab results for Pleasanton / Zone 7.

Source: State Water Board, Division of Drinking Water (DDW), SDWIS/EDT library.
  https://www.waterboards.ca.gov/drinking_water/certlic/drinkingwater/EDTlibrary.html
  SDWIS5.zip  Jan 1, 2026 to present
  SDWIS4.zip  Jan 1, 2023 to Dec 31, 2025   (--history)
  SDWIS3.zip  Jan 1, 2019 to Dec 31, 2022   (--history)

The files are tab-delimited, Latin-1 encoded, and cover every analyte. This
script keeps only PFAS rows for the selected water systems and writes a tidy
CSV + JSON snapshot, a small sample, and a manifest with the Merkle root under
data/snapshots/<YYYY-MM-DD>/.

Standard library only. Raw downloads are cached in data/raw/ (git-ignored).

Usage:
  python3 aggregator/ingest.py                    # current year (SDWIS5)
  python3 aggregator/ingest.py --history          # + SDWIS4 and SDWIS3 (2019 on)
  python3 aggregator/ingest.py --offline          # use cached raw files only
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import hashlib
import io
import json
import os
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    RECORD_FIELDS,
    SCHEMA,
    leaf_hash,
    merkle_root,
    sha256_hex,
    sort_records,
)

REPO = Path(__file__).resolve().parents[1]

EDT_PAGE = "https://www.waterboards.ca.gov/drinking_water/certlic/drinkingwater/EDTlibrary.html"
EDT_BASE = "https://www.waterboards.ca.gov/drinking_water/certlic/drinkingwater/documents/edtlibrary/"
SOURCES = {
    "SDWIS5": {"url": EDT_BASE + "SDWIS5.zip", "member": "SDWIS5.tab", "coverage": "2026-01-01 to present"},
    "SDWIS4": {"url": EDT_BASE + "SDWIS4.zip", "member": "SDWIS4.tab", "coverage": "2023-01-01 to 2025-12-31"},
    "SDWIS3": {"url": EDT_BASE + "SDWIS3.zip", "member": "SDWIS3.tab", "coverage": "2019-01-01 to 2022-12-31"},
}

# Water systems in the Pleasanton / Zone 7 area.
SYSTEMS = {
    "CA0110010": "ZONE 7 WATER AGENCY",
    "CA0110008": "CITY OF PLEASANTON",
    "CA0110018": "SFPUC-PLEASANTON WELLS",
}

PFAS_NAME = re.compile(r"PERFLUORO|HFPO|ADONA|FLUOROTELOMER", re.I)

# DDW analyte codes -> short names, used when the source name has no "(ABBR)".
ANALYTE_SHORT = {
    "2810": "PFTA", "2811": "PFTRDA", "2815": "ADONA", "2816": "HFPO-DA",
    "2820": "6:2 FTS", "2821": "4:2 FTS", "2822": "8:2 FTS",
    "2823": "PFMPA", "2825": "PFMBA", "2826": "PFEESA",
}

csv.field_size_limit(10**8)


def download(url: str, dest: Path, offline: bool) -> None:
    if dest.exists() and dest.stat().st_size > 0:
        return
    if offline:
        raise SystemExit(f"--offline set but {dest} is not cached")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "VerdantWatch-aggregator/0.1 (+https://verdantwatch.org)"})
    with urllib.request.urlopen(req, timeout=300) as resp, open(tmp, "wb") as out:
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            out.write(chunk)
    os.replace(tmp, dest)


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def iso_date(value: str) -> str:
    value = value.strip()
    if not value:
        return ""
    for fmt in ("%m-%d-%Y", "%Y-%m-%d", "%m/%d/%Y"):
        try:
            return dt.datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            pass
    return value


def short_analyte(code: str, name: str) -> str:
    if code in ANALYTE_SHORT:
        return ANALYTE_SHORT[code]
    m = re.search(r"\(([^)]+)\)\s*$", name)
    if m:
        return m.group(1).strip()
    return name.strip()


def normalize_number(value: str) -> str | None:
    """Keep the source value as a plain decimal string; blank stays None."""
    value = value.strip()
    if value == "":
        return None
    try:
        float(value)
    except ValueError:
        return value
    if "." in value:
        value = value.rstrip("0").rstrip(".")
    return value or "0"


def normalize_row(row: dict, source_key: str, source_url: str) -> dict:
    g = lambda k: (row.get(k) or "").strip()
    lt = g("Less Than Reporting Level").upper()
    qualifier = "<" if lt == "Y" else "="
    result = None if qualifier == "<" else normalize_number(g("Result"))
    units = g("Units of Measure").upper()
    units = {"NG/L": "ng/L", "UG/L": "ug/L"}.get(units, units)
    name = g("Analyte Name")
    return {
        "source_dataset": "CA DDW SDWIS/EDT drinking water lab results",
        "source_file": source_key,
        "system_id": g("Water System Number"),
        "system_name": g("Water System Name"),
        "source_id": g("PS Code"),
        "source_name": g("Sampling Point Name"),
        "facility_type": g("Facility Type"),
        "facility_status": g("Facility Status"),
        "sample_date": iso_date(g("Sample Date")),
        "sample_time": g("Sample Time"),
        "analysis_date": iso_date(g("Analysis Date")),
        "analyte_code": g("Analyte Code"),
        "analyte": short_analyte(g("Analyte Code"), name),
        "analyte_name": name,
        "qualifier": qualifier,
        "result": result,
        "units": units,
        # Older rows (mostly 2019-2020) carry 0 when no reporting level was recorded.
        "reporting_limit": None if normalize_number(g("Reporting Level")) in (None, "0") else normalize_number(g("Reporting Level")),
        "method": g("Method"),
        "lab_name": g("Lab Name"),
        "source_url": source_url,
    }


def iter_source_rows(zip_path: Path, member: str):
    with zipfile.ZipFile(zip_path) as z:
        with z.open(member) as raw:
            text = io.TextIOWrapper(raw, encoding="latin-1", newline="")
            reader = csv.reader(text, delimiter="\t")
            header = [h.strip() for h in next(reader)]
            for row in reader:
                if len(row) < len(header):
                    continue
                yield dict(zip(header, row))


def assign_ids(records: list[dict]) -> None:
    """record_id = natural key; identical natural keys get duplicate_index 1, 2, ...

    The natural key is system/source/date/time/analyte/analysis date/lab. Where
    the source repeats a key with different values (seen in SDWIS3), the rows
    are ordered by their canonical content so the ids do not depend on file order.
    """
    groups: dict[str, list[dict]] = {}
    for r in records:
        key = "|".join([
            r["source_file"], r["source_id"], r["sample_date"], r["sample_time"],
            r["analyte_code"], r["analysis_date"], r["lab_name"],
        ])
        groups.setdefault(key, []).append(r)
    for key, rows in groups.items():
        rows.sort(key=lambda r: json.dumps(r, sort_keys=True))
        for i, r in enumerate(rows):
            r["duplicate_index"] = i
            r["record_id"] = key if i == 0 else f"{key}#{i}"


def collect(zip_path: Path, source_key: str, systems: set[str]) -> list[dict]:
    url = SOURCES[source_key]["url"]
    out = []
    for row in iter_source_rows(zip_path, SOURCES[source_key]["member"]):
        if (row.get("Water System Number") or "").strip() not in systems:
            continue
        if not PFAS_NAME.search(row.get("Analyte Name") or ""):
            continue
        out.append(normalize_row(row, source_key, url))
    return out


def ensure_not_anchored(out_dir: Path) -> None:
    path = out_dir / "manifest.json"
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8"))
        tx_hash = (existing.get("anchor") or {}).get("tx_hash")
        if tx_hash:
            raise SystemExit(
                f"Refusing to overwrite anchored snapshot {out_dir} (transaction {tx_hash}). "
                "Choose another --snapshot-date to create a new snapshot."
            )


def write_snapshot(records: list[dict], out_dir: Path, sources_meta: list[dict], sample_size: int) -> dict:
    ensure_not_anchored(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    records = sort_records(records)
    leaves = [leaf_hash(r) for r in records]
    root = merkle_root(leaves)

    csv_path = out_dir / "pfas_normalized.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=RECORD_FIELDS, lineterminator="\n")
        w.writeheader()
        for r in records:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in RECORD_FIELDS})

    json_path = out_dir / "pfas_normalized.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        f.write("\n")

    # Committed copy of the full normalized snapshot, gzip -9 with mtime 0 so the
    # bytes are reproducible. The dashboard loads this file.
    gz_path = out_dir / "pfas_normalized.json.gz"
    with open(gz_path, "wb") as raw_out:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw_out, compresslevel=9, mtime=0) as gz:
            gz.write(json_path.read_bytes())

    # Small committed sample: spread evenly across the sorted snapshot.
    step = max(1, len(records) // sample_size) if sample_size else 1
    sample = records[::step][:sample_size]
    with open(out_dir / "pfas_sample.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=RECORD_FIELDS, lineterminator="\n")
        w.writeheader()
        for r in sample:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in RECORD_FIELDS})

    leaves_path = out_dir / "leaves.json"
    with open(leaves_path, "w", encoding="utf-8") as f:
        json.dump([{"record_id": r["record_id"], "leaf": h} for r, h in zip(records, leaves)], f, separators=(",", ":"))
        f.write("\n")

    manifest = {
        "schema": SCHEMA,
        "snapshot": out_dir.name,
        "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "area": "Pleasanton / Zone 7 Water Agency, Alameda County, California",
        "systems": SYSTEMS,
        "record_count": len(records),
        "merkle_root": root,
        "leaf_hash": "SHA-256(0x00 || canonical JSON of record, sorted keys, no whitespace, UTF-8)",
        "node_hash": "SHA-256(0x01 || left || right); odd node promoted unchanged",
        "leaf_order": "records sorted by record_id, then leaf hash",
        "sources": sources_meta,
        "files": {
            "pfas_normalized.csv": {"sha256": file_sha256(csv_path), "bytes": csv_path.stat().st_size, "committed": False},
            "pfas_normalized.json": {"sha256": file_sha256(json_path), "bytes": json_path.stat().st_size, "committed": False},
            "leaves.json": {"sha256": file_sha256(leaves_path), "bytes": leaves_path.stat().st_size, "committed": False},
            "pfas_normalized.json.gz": {"sha256": file_sha256(gz_path), "bytes": gz_path.stat().st_size, "committed": True},
            "pfas_sample.csv": {"sha256": file_sha256(out_dir / "pfas_sample.csv"), "rows": len(sample), "committed": True},
        },
        "anchor": {
            "network": "preprod",
            "status": "not anchored",
            "tx_hash": None,
            "metadata_label": 202701,
        },
    }
    with open(out_dir / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return manifest


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--snapshot-date", default=dt.date.today().isoformat())
    ap.add_argument("--history", action="store_true", help="also ingest SDWIS4 (2023-2025) and SDWIS3 (2019-2022)")
    ap.add_argument("--offline", action="store_true", help="never download; fail if raw files are missing")
    ap.add_argument("--raw-dir", default=str(REPO / "data" / "raw"))
    ap.add_argument("--out-root", default=str(REPO / "data" / "snapshots"))
    ap.add_argument("--systems", default=",".join(SYSTEMS))
    ap.add_argument("--sample-size", type=int, default=150)
    args = ap.parse_args(argv)

    ensure_not_anchored(Path(args.out_root) / args.snapshot_date)
    systems = {s.strip() for s in args.systems.split(",") if s.strip()}
    keys = ["SDWIS5"] + (["SDWIS4", "SDWIS3"] if args.history else [])
    raw_dir = Path(args.raw_dir)
    records: list[dict] = []
    sources_meta = []
    for key in keys:
        zp = raw_dir / f"{key}.zip"
        download(SOURCES[key]["url"], zp, args.offline)
        rows = collect(zp, key, systems)
        records.extend(rows)
        sources_meta.append({
            "key": key,
            "dataset": "CA DDW SDWIS/EDT drinking water lab results",
            "index_page": EDT_PAGE,
            "url": SOURCES[key]["url"],
            "coverage": SOURCES[key]["coverage"],
            "zip_sha256": file_sha256(zp),
            "zip_bytes": zp.stat().st_size,
            "pfas_rows_selected": len(rows),
        })
        print(f"{key}: {len(rows)} PFAS rows for {sorted(systems)}", file=sys.stderr)

    assign_ids(records)
    out_dir = Path(args.out_root) / args.snapshot_date
    manifest = write_snapshot(records, out_dir, sources_meta, args.sample_size)
    print(json.dumps({"snapshot": str(out_dir), "record_count": manifest["record_count"], "merkle_root": manifest["merkle_root"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
