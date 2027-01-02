# Changelog

## Unreleased (2027-01-01): first Cardano preprod anchor
- Anchored the 2027-01-01 snapshot (6,787 records) on Cardano preprod under metadata label 202701: [transaction `1e9882d66cba2e7b71fbcffa6bc78731a9091f46d1a1e96947100447a0114b9f`](https://preprod.cexplorer.io/tx/1e9882d66cba2e7b71fbcffa6bc78731a9091f46d1a1e96947100447a0114b9f). Metadata read back from Koios matches the manifest root.
- Recorded the anchor in the snapshot manifest and added the transaction, explorer links, and verification note to `dashboard/aggregator.html`.
- Made `aggregator/ingest.py` refuse to overwrite an already anchored snapshot.

## Unreleased (2027-01-01): PFAS aggregator sprint 1 prototype
- Added `aggregator/ingest.py`: downloads CA DDW SDWIS/EDT lab results (SDWIS5, plus SDWIS4 and SDWIS3 with `--history`) and normalizes PFAS rows for Zone 7, City of Pleasanton, and SFPUC-Pleasanton Wells.
- Added SHA-256 record hashing, Merkle root manifest, inclusion proofs (`aggregator/merkle.py`), and `aggregator/verify.py`.
- Added `anchor/` Cardano preprod prototype (MeshJS + Koios preprod, metadata label 202701). Dry-run build only; nothing submitted, preprod wallet unfunded. Not production.
- Added `dashboard/aggregator.html` prototype with EPA MCL comparison, regulatory status note, and browser verification.
- Added unit tests. README Current Status updated to describe the prototype honestly.


## Unreleased (2026-12-10)
- README and repository description rewritten as a clean evergreen mission (PFAS monitoring with Cardano-anchored data). Removed Catalyst Fund 15 references.
- README corrected to describe only what is in the repository.

## 2025-11-22
- Initial setup: repository, README, mock_sensor.py.
- Added proposal information to the README.
