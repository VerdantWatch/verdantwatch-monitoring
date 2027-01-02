#!/usr/bin/env node
// Read a VerdantWatch anchor back from Cardano PREPROD via Koios and compare
// the Merkle root in its metadata with the local manifest.
//
//   node src/read.mjs --tx <tx hash> --manifest ../data/snapshots/2027-01-01/manifest.json
//   node src/read.mjs --tx-hex out/dry_run_tx.signed.hex --manifest ...   # offline check of a built tx
//
// Exit 0 = root matches, 1 = mismatch or not found.
import fs from "node:fs";
import path from "node:path";
import { resolveTxHash } from "@meshsdk/core";
import { KOIOS_PREPROD, METADATA_LABEL, REPO_ROOT, assertPreprodUrl } from "./config.mjs";
import { decodeTxMetadata } from "./decode.mjs";

function arg(name, fallback) {
  const i = process.argv.indexOf(name);
  return i >= 0 ? process.argv[i + 1] : fallback;
}

async function koiosPost(endpoint, body) {
  const url = assertPreprodUrl(KOIOS_PREPROD + endpoint);
  const res = await fetch(url, {
    method: "POST",
    headers: { "content-type": "application/json", accept: "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error("Koios " + endpoint + " HTTP " + res.status);
  return res.json();
}

async function main() {
  const manifestPath = path.resolve(arg("--manifest", path.join(REPO_ROOT, "data/snapshots/2027-01-01/manifest.json")));
  const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf8"));
  const txHash = arg("--tx");
  const txHexFile = arg("--tx-hex");
  let metadata = null;
  let info = null;
  let source;

  if (txHexFile) {
    const hex = fs.readFileSync(txHexFile, "utf8").trim();
    metadata = decodeTxMetadata(hex);
    source = "local signed tx hex " + txHexFile + " (tx hash " + resolveTxHash(hex) + ")";
  } else if (txHash) {
    if (!/^[0-9a-f]{64}$/.test(txHash)) throw new Error("--tx must be a 64-hex transaction hash");
    const rows = await koiosPost("/tx_metadata", { _tx_hashes: [txHash] });
    const row = rows.find((r) => r.tx_hash === txHash);
    metadata = row ? row.metadata : null;
    const infos = await koiosPost("/tx_info", { _tx_hashes: [txHash] });
    info = infos.find((r) => r.tx_hash === txHash) || null;
    source = KOIOS_PREPROD + "/tx_metadata";
  } else {
    throw new Error("give --tx <hash> or --tx-hex <file>");
  }

  const entry = metadata ? metadata[String(METADATA_LABEL)] : null;
  const onchainRoot = entry ? entry.root : null;
  const match = !!onchainRoot && onchainRoot === manifest.merkle_root;
  const result = {
    network: "preprod",
    source,
    metadata_label: METADATA_LABEL,
    tx_found: metadata !== null,
    block_height: info ? info.block_height : null,
    block_time_utc: info && info.tx_timestamp ? new Date(info.tx_timestamp * 1000).toISOString() : null,
    confirmations: info ? info.num_confirmations : null,
    onchain_metadata: entry,
    onchain_root: onchainRoot,
    manifest_root: manifest.merkle_root,
    root_matches: match,
  };
  console.log(JSON.stringify(result, null, 2));
  process.exit(match ? 0 : 1);
}

main().catch((e) => { console.error("ERROR:", e.message || e); process.exit(1); });
