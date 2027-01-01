# Changelog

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
