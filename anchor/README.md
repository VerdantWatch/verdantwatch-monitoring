# Cardano preprod anchoring prototype (testnet only)

Builds a Cardano **preprod** transaction that carries a snapshot's Merkle root in transaction metadata, and reads metadata back from Koios preprod to compare it with the local manifest. Nothing here uses mainnet, and nothing uses Blockfrost (which shuts down on January 31, 2027).

- Library: MeshJS `@meshsdk/core` 2.0.1
- Chain access: Koios preprod public API, https://preprod.koios.rest/api/v1 (no key)
- Metadata label: **202701**. The sprint brief suggested 1870, but 1870 is registered in the CIP-10 registry to "Open Badges v2.0 compliant metadata", so this prototype avoids it. 202701 is not registered.

Metadata under label 202701:

    { "app": "VerdantWatch", "t": "pfas-snapshot", "v": 1, "net": "preprod",
      "schema": "vw-pfas-merkle-v1", "snap": "2027-01-01", "alg": "sha256-merkle-v1",
      "root": "<64 hex Merkle root>", "n": <record count>,
      "src": ["SDWIS5:<first 16 hex of zip sha256>", ...] }

## Commands

    cd anchor
    npm install
    npm run wallet          # creates the preprod wallet if missing; prints only the public address
    npm run anchor:dry-run  # builds and signs; submits nothing
    npm run read:dry-run    # decodes the built tx and compares its root with the manifest

    # After funding and submitting (submission requires the explicit --submit flag):
    node src/anchor.mjs --manifest ../data/snapshots/2027-01-01/manifest.json --submit
    node src/read.mjs --tx <tx hash> --manifest ../data/snapshots/2027-01-01/manifest.json

## Wallet

The preprod wallet mnemonic is stored only at `/workspace/verdantwatch/secrets/preprod-wallet.json` (mode 0600), outside the repository. `secrets/`, `**/preprod-wallet.json`, `*.mnemonic` and `*.skey` are git-ignored. Set `VW_PREPROD_WALLET` to use another path.

## Dry run

If the wallet has no preprod UTxOs, `anchor.mjs` builds against a synthetic placeholder input so the transaction and metadata encoding can be checked. The result is marked `dry_run: true` and cannot be submitted. `--submit` refuses to run while the wallet is unfunded.
