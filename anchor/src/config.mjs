// Shared configuration for the VerdantWatch preprod anchoring prototype.
// TESTNET ONLY. Nothing here talks to Cardano mainnet.
import path from "node:path";
import { fileURLToPath } from "node:url";

export const NETWORK = "preprod";
export const KOIOS_PREPROD = "https://preprod.koios.rest/api/v1";

// Metadata label. The sprint brief suggested 1870, but 1870 is registered in the
// CIP-10 metadata registry to "Open Badges v2.0 compliant metadata"
// (https://github.com/cardano-foundation/CIPs/blob/master/CIP-0010/registry.json),
// so this prototype uses 202701, which was not in the registry on 2027-01-01.
// It is NOT registered; registration would be a later CIP-10 pull request.
export const METADATA_LABEL = 202701;
export const SUGGESTED_LABEL_REJECTED = 1870;

export const REPO_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
export const WALLET_PATH = process.env.VW_PREPROD_WALLET || "/workspace/verdantwatch/secrets/preprod-wallet.json";

export function assertPreprodUrl(url) {
  const u = new URL(url);
  if (u.hostname !== "preprod.koios.rest") {
    throw new Error("Refusing non-preprod endpoint: " + u.hostname + ". This prototype is testnet only.");
  }
  return url;
}
