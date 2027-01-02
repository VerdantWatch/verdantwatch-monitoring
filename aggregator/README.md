# PFAS data aggregator (sprint 1 prototype)

Pulls public California drinking-water PFAS lab results for the Pleasanton / Zone 7 area, normalizes them, and fingerprints each snapshot with a Merkle root. Prototype, not a production service.

## Sources

State Water Board, Division of Drinking Water (DDW), SDWIS/EDT library:
https://www.waterboards.ca.gov/drinking_water/certlic/drinkingwater/EDTlibrary.html

| File | Coverage | URL |
|---|---|---|
| SDWIS5.zip | 2026-01-01 to present | https://www.waterboards.ca.gov/drinking_water/certlic/drinkingwater/documents/edtlibrary/SDWIS5.zip |
| SDWIS4.zip | 2023-01-01 to 2025-12-31 | https://www.waterboards.ca.gov/drinking_water/certlic/drinkingwater/documents/edtlibrary/SDWIS4.zip |
| SDWIS3.zip | 2019-01-01 to 2022-12-31 | https://www.waterboards.ca.gov/drinking_water/certlic/drinkingwater/documents/edtlibrary/SDWIS3.zip |

Water systems included: CA0110010 Zone 7 Water Agency, CA0110008 City of Pleasanton, CA0110018 SFPUC-Pleasanton Wells.

The City of Pleasanton wells have no PFAS rows in the 2026 file (SDWIS5). Their well-level results run from 2019-05-22 to 2024-11-21 and are in SDWIS3 and SDWIS4, which is why `--history` exists.

## Run

Python 3.9+ standard library only.

    python3 aggregator/ingest.py --history          # download, normalize, write snapshot + manifest
    python3 aggregator/merkle.py data/snapshots/2027-01-01
    python3 aggregator/verify.py data/snapshots/2027-01-01
    python3 aggregator/merkle.py data/snapshots/2027-01-01 --proof "<record_id>" > proof.json
    python3 aggregator/verify.py --bundle proof.json
    python3 -m unittest discover -s tests -v

Raw zips are cached in `data/raw/` (git-ignored). `--offline` uses the cache only. `--snapshot-date YYYY-MM-DD` sets the folder name. Ingest refuses to overwrite a snapshot that already has an anchor transaction.

## Normalized fields

`record_id, source_dataset, source_file, system_id, system_name, source_id, source_name, facility_type, facility_status, sample_date, sample_time, analysis_date, analyte_code, analyte, analyte_name, qualifier, result, units, reporting_limit, method, lab_name, duplicate_index, source_url`

- `source_id` is the DDW sampling point code (PS Code), which identifies the well, treatment plant, intake or reservoir.
- `qualifier` is `<` for non-detects. Non-detects have `result = null`, never 0.
- `reporting_limit` is null when the source recorded 0 (mostly 2019-2020 rows).
- Numbers are kept as decimal strings with trailing zeros removed.
- `record_id` = `source_file|source_id|sample_date|sample_time|analyte_code|analysis_date|lab_name`. When the source repeats that key with different values (20 rows in SDWIS3), later rows get `#1`, `#2` by content order.

## Hash scheme (vw-pfas-merkle-v1)

- canonical JSON: keys sorted, no whitespace, UTF-8, non-ASCII not escaped
- leaf = SHA-256(0x00 || canonical JSON of the record)
- node = SHA-256(0x01 || left || right); an odd node at the end of a level is promoted unchanged
- leaf order: records sorted by `record_id`, then leaf hash

`dashboard/verify.js` re-implements the same rules in the browser.

## Snapshot folder

`data/snapshots/YYYY-MM-DD/` holds `manifest.json`, `pfas_normalized.json.gz` and `pfas_sample.csv` in git. The full CSV/JSON, `leaves.json` and `proofs.json` are regenerated locally and git-ignored.
