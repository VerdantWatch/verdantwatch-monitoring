#!/usr/bin/env node
// Build (and optionally submit) a Cardano PREPROD transaction that carries a
// snapshot's Merkle root in transaction metadata.
//
//   node src/anchor.mjs --manifest ../data/snapshots/2027-01-01/manifest.json            # dry run if unfunded
//   node src/anchor.mjs --manifest ../data/snapshots/2027-01-01/manifest.json --submit   # only when funded
//
// Without --submit nothing is sent to the network. If the wallet has no
// preprod UTxOs, the transaction is built against a synthetic placeholder
// input so the build and metadata encoding can be checked; that transaction
// is marked dry_run and cannot be submitted.
// TESTNET ONLY: the Koios endpoint is pinned to preprod.koios.rest.
import fs from "node:fs";
import path from "node:path";
import { KoiosProvider, MeshTxBuilder, resolveTxHash } from "@meshsdk/core";
import { decodeTxMetadata, txFeeLovelace } from "./decode.mjs";
import { KOIOS_PREPROD, METADATA_LABEL, REPO_ROOT, assertPreprodUrl } from "./config.mjs";
import { buildMetadata } from "./metadata.mjs";
import { loadWallet, walletAddress } from "./wallet.mjs";

function arg(name, fallback) {
  const i = process.argv.indexOf(name);
  return i >= 0 ? process.argv[i + 1] : fallback;
}

async function main() {
  const manifestPath = path.resolve(arg("--manifest", path.join(REPO_ROOT, "data/snapshots/2027-01-01/manifest.json")));
  const submit = process.argv.includes("--submit");
  const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf8"));
  if (!/^[0-9a-f]{64}$/.test(manifest.merkle_root)) throw new Error("manifest merkle_root is not a SHA-256 hex string");

  const provider = new KoiosProvider("preprod");
  const wallet = await loadWallet();
  const address = await walletAddress(wallet);
  const utxos = await provider.fetchAddressUTxOs(address);

  let inputs = utxos;
  let dryRun = false;
  if (!utxos.length) {
    dryRun = true;
    inputs = [{
      input: { txHash: "00".repeat(32), outputIndex: 0 },
      output: { address, amount: [{ unit: "lovelace", quantity: "10000000" }] },
    }];
  }
  if (submit && dryRun) {
    throw new Error("Wallet has no preprod UTxOs; fund " + address + " from the preprod faucet first. Nothing submitted.");
  }

  const metadata = buildMetadata(manifest);
  const pp = await provider.fetchProtocolParameters();
  const txBuilder = new MeshTxBuilder({ fetcher: provider, network: "preprod", params: pp });
  txBuilder
    .selectUtxosFrom(inputs)
    .changeAddress(address)
    .metadataValue(METADATA_LABEL, metadata[METADATA_LABEL])
    .setNetwork("preprod");
  const unsigned = await txBuilder.complete();
  const signed = await wallet.signTx(unsigned, false, true);
  const txHash = resolveTxHash(signed);
  fs.mkdirSync(path.join(REPO_ROOT, "anchor", "out"), { recursive: true });
  fs.writeFileSync(path.join(REPO_ROOT, "anchor", "out", "last_built.signed.hex"), signed + "\n");
  const decoded = decodeTxMetadata(signed);
  const onTx = decoded ? decoded[String(METADATA_LABEL)] : null;
  const rootMatches = !!onTx && onTx.root === manifest.merkle_root;

  const result = {
    network: "preprod",
    provider: KOIOS_PREPROD,
    address,
    wallet_utxo_count: utxos.length,
    dry_run: dryRun,
    dry_run_note: dryRun ? "Built against a synthetic placeholder input because the wallet is unfunded. Not submittable." : null,
    metadata_label: METADATA_LABEL,
    manifest: path.relative(REPO_ROOT, manifestPath),
    merkle_root: manifest.merkle_root,
    record_count: manifest.record_count,
    tx_hash: txHash,
    tx_size_bytes: signed.length / 2,
    fee_lovelace: txFeeLovelace(signed),
    decoded_metadata: decoded,
    metadata_root_matches_manifest: rootMatches,
    submitted: false,
  };

  if (submit) {
    const hash = await provider.submitTx(signed);
    result.submitted = true;
    result.submitted_tx_hash = hash;
  }

  const outDir = path.join(REPO_ROOT, "anchor", "out");
  fs.mkdirSync(outDir, { recursive: true });
  fs.writeFileSync(path.join(outDir, dryRun ? "dry_run_tx.signed.hex" : "anchor_tx.signed.hex"), signed + "\n");
  fs.writeFileSync(path.join(outDir, dryRun ? "dry_run_result.json" : "anchor_result.json"), JSON.stringify(result, null, 2) + "\n");
  console.log(JSON.stringify(result, null, 2));
  if (!rootMatches) process.exit(1);
}

main().catch((e) => { console.error("ERROR:", e.message || e); process.exit(1); });
