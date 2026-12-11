# VerdantWatch: PFAS Monitoring with Cardano-Anchored Data

**Relentless Vigilance of Earth's vital resources.**

VerdantWatch is developing open, verifiable monitoring for PFAS and PFOS, the "forever chemicals" found in water. Our goal is to pair PFAS measurements with a tamper-evident record on the Cardano blockchain, so communities, researchers, utilities, and regulators can confirm that a result has not been changed since it was recorded.

This repository holds our early prototype work. It is a starting point, not a deployed system.

## Current Status

- Early-stage prototype. No field sensors are deployed yet.
- `code/mock_sensor.py` generates simulated readings (PFAS in ppt, air quality index, soil moisture, and a biodiversity index) every 5 seconds.
- `dashboard/index.html` is a static HTML mockup of a future dashboard.
- `data/sample_eco_data.csv` contains two rows of sample data.
- Cardano anchoring and on-chain verification are planned. They are not implemented in this repository yet.

## Quick Start

Requires Python 3. No extra packages are needed.

```bash
git clone https://github.com/VerdantWatch/verdantwatch-monitoring.git
cd verdantwatch-monitoring
python3 code/mock_sensor.py
```

The mock sensor prints a new simulated reading every 5 seconds. Press Ctrl+C to stop.

To view the dashboard mockup, open `dashboard/index.html` in a web browser.

## Repository Contents

```text
code/       mock_sensor.py: simulated sensor readings (Python 3, standard library only)
dashboard/  index.html: static dashboard mockup
data/       sample_eco_data.csv: sample simulated readings
CHANGELOG.md
LICENSE     MIT License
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
