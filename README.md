# VerdantWatch: PFAS Monitoring with Cardano-Anchored Data

**Relentless Vigilance of Earth's vital resources.**

VerdantWatch is developing open, verifiable monitoring for PFAS and PFOS, the "forever chemicals" found in water. Our goal is to pair PFAS measurements with a tamper-evident record on the Cardano blockchain, so communities, researchers, utilities, and regulators can confirm that a result has not been changed since it was recorded.

This repository holds our early prototype work. It is a starting point, not a deployed system.

## Current Status

Sprint 1 prototype of an open PFAS data aggregator (January 1, 2027). This is prototype work, not a production service.

- **Ingest (working):** `aggregator/ingest.py` downloads the public California DDW SDWIS/EDT drinking-water lab results and normalizes the PFAS rows for Zone 7 Water Agency, the City of Pleasanton, and SFPUC-Pleasanton Wells (2019 to November 2026) into tidy CSV/JSON.
- **Hashing (working):** each normalized record is hashed with SHA-256 over canonical JSON, and a Merkle root is written to a manifest. `aggregator/verify.py` recomputes the root and checks a record's inclusion proof.
- **Cardano anchoring (preprod prototype, not yet on chain):** `anchor/` uses MeshJS and the Koios preprod API to build a preprod transaction carrying the Merkle root in metadata (label 202701). A dry run builds and signs the transaction, but nothing has been submitted because the preprod wallet is not funded yet. Nothing uses mainnet.
- **Dashboard (prototype):** `dashboard/aggregator.html` shows Pleasanton / Zone 7 results against the EPA MCLs, with the current regulatory status, and a browser verify widget that recomputes a record's hash and proof. It is not hosted anywhere.
- The earlier `code/mock_sensor.py` and `dashboard/index.html` mockup are unchanged. No field sensors are deployed.
- Anchoring proves that a snapshot has not changed since it was recorded. It does not prove that a lab result was correct.

## Quick Start

Requires Python 3. No extra packages are needed for the mock sensor, ingest, or verification. The anchoring prototype needs Node.js.

```bash
git clone https://github.com/VerdantWatch/verdantwatch-monitoring.git
cd verdantwatch-monitoring
python3 code/mock_sensor.py
```

The mock sensor prints a new simulated reading every 5 seconds. Press Ctrl+C to stop.

To view the dashboard mockup, open `dashboard/index.html` in a web browser.

## Repository Contents

```text
aggregator/  ingest.py, merkle.py, verify.py, common.py: PFAS ingest, hashing, Merkle root, verification
anchor/      MeshJS + Koios preprod anchoring prototype (testnet only)
code/        mock_sensor.py: simulated sensor readings (Python 3, standard library only)
dashboard/   aggregator.html: PFAS aggregator dashboard prototype with browser verification
             index.html: earlier static dashboard mockup
data/        snapshots/2027-01-01/: manifest, gzipped normalized snapshot, small sample CSV
             sample_eco_data.csv: sample simulated readings
tests/       unit tests for ingest, hashing, and Merkle proofs
CHANGELOG.md
LICENSE      MIT License
```

Aggregator quick start:

```bash
python3 aggregator/ingest.py --history
python3 aggregator/verify.py data/snapshots/2027-01-01
python3 -m unittest discover -s tests -v
python3 -m http.server 8000   # then open http://localhost:8000/dashboard/aggregator.html
```

## Planned Direction

- Evaluate PFAS sensing options that can report results digitally
- Record readings with timestamps and anchor a verifiable fingerprint of the data on Cardano
- Replace the dashboard mockup with a view that shows readings alongside their verification status
- Evaluate Layer 2 scaling (such as Cardano Hydra) if continuous field sensors later require high-frequency live streaming.

## Get Involved

We welcome conversations with sensor developers, Cardano developers, water utilities, and environmental organizations interested in verifiable PFAS monitoring. Contact us at [contact@verdantwatch.org](mailto:contact@verdantwatch.org).

---

MIT License • VerdantWatch LLC • [contact@verdantwatch.org](mailto:contact@verdantwatch.org) • [verdantwatch.org](https://verdantwatch.org)
