#!/usr/bin/env node
// Generate (or show) the VerdantWatch Cardano PREPROD wallet.
//
//   node src/wallet.mjs            # create if missing, otherwise just show the address
//
// The mnemonic is written ONLY to /workspace/verdantwatch/secrets/preprod-wallet.json
// with mode 0600. It is never printed. Only the public preprod address is printed.
import fs from "node:fs";
import path from "node:path";
import { MeshWallet, generateMnemonic } from "@meshsdk/core";
import { WALLET_PATH } from "./config.mjs";

export async function loadWallet() {
  const data = JSON.parse(fs.readFileSync(WALLET_PATH, "utf8"));
  if (data.network !== "preprod") throw new Error("wallet file is not marked preprod");
  const wallet = new MeshWallet({ networkId: 0, key: { type: "mnemonic", words: Array.isArray(data.mnemonic) ? data.mnemonic : data.mnemonic.trim().split(/\s+/) } });
  return wallet;
}

export async function walletAddress(wallet) {
  const addr = await wallet.getChangeAddress();
  if (!addr.startsWith("addr_test1")) throw new Error("derived address is not a testnet address");
  return addr;
}

async function main() {
  if (!fs.existsSync(WALLET_PATH)) {
    const mnemonic = generateMnemonic(256);
    fs.mkdirSync(path.dirname(WALLET_PATH), { recursive: true, mode: 0o700 });
    const body = JSON.stringify({
      network: "preprod",
      purpose: "VerdantWatch PFAS aggregator anchoring prototype (testnet only)",
      created_at: new Date().toISOString(),
      mnemonic,
    }, null, 2) + "\n";
    fs.writeFileSync(WALLET_PATH, body, { mode: 0o600, flag: "wx" });
    fs.chmodSync(WALLET_PATH, 0o600);
    console.error("Created new preprod wallet file at " + WALLET_PATH + " (mode 0600).");
  }
  const wallet = await loadWallet();
  const address = await walletAddress(wallet);
  const st = fs.statSync(WALLET_PATH);
  console.log(JSON.stringify({ network: "preprod", address, wallet_file_mode: (st.mode & 0o777).toString(8) }, null, 2));
}

if (import.meta.url === "file://" + process.argv[1]) {
  main().catch((e) => { console.error(e.message); process.exit(1); });
}
