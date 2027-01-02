// Build the transaction-metadata payload for a snapshot manifest.
import { METADATA_LABEL } from "./config.mjs";

// Cardano metadata text strings are limited to 64 bytes each. Every string
// below is checked against that limit.
export function chunk64(str) {
  const bytes = Buffer.from(str, "utf8");
  if (bytes.length <= 64) return str;
  const out = [];
  for (let i = 0; i < bytes.length; i += 64) out.push(bytes.subarray(i, i + 64).toString("utf8"));
  return out;
}

export function buildMetadata(manifest) {
  const payload = {
    app: "VerdantWatch",
    t: "pfas-snapshot",
    v: 1,
    net: "preprod",
    schema: manifest.schema,
    snap: manifest.snapshot,
    alg: "sha256-merkle-v1",
    root: manifest.merkle_root,
    n: manifest.record_count,
    src: manifest.sources.map((s) => s.key + ":" + s.zip_sha256.slice(0, 16)),
  };
  for (const [k, v] of Object.entries(payload)) {
    const vals = Array.isArray(v) ? v : [v];
    for (const s of vals) {
      if (typeof s === "string" && Buffer.byteLength(s, "utf8") > 64) {
        throw new Error("metadata string too long for key " + k);
      }
    }
  }
  return { [METADATA_LABEL]: payload };
}
