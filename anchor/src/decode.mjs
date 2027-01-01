// Decode transaction metadata from a signed transaction CBOR hex using Mesh's
// bundled Cardano serialization library. Returns { "<label>": {...} }.
import { core } from "@meshsdk/core";

function conv(x) {
  try { const t = x.asText(); if (t !== undefined && t !== null) return t; } catch {}
  try { const t = x.asInteger(); if (t !== undefined && t !== null) return Number(t.toString()); } catch {}
  try { const t = x.asBytes(); if (t !== undefined && t !== null) return Buffer.from(t).toString("hex"); } catch {}
  try {
    const l = x.asList();
    if (l) {
      const out = [];
      for (let i = 0; i < Number(l.getLength()); i++) out.push(conv(l.get(i)));
      return out;
    }
  } catch {}
  try {
    const mp = x.asMap();
    if (mp) return convMap(mp);
  } catch {}
  return null;
}

function convMap(mp) {
  const out = {};
  const keys = mp.getKeys();
  for (let i = 0; i < Number(keys.getLength()); i++) {
    const k = keys.get(i);
    out[String(conv(k))] = conv(mp.get(k));
  }
  return out;
}

export function decodeTxMetadata(txHex) {
  const tx = core.Transaction.fromCbor(core.HexBlob(txHex.trim()));
  const md = tx.auxiliaryData()?.metadata()?.metadata();
  if (!md) return null;
  const out = {};
  for (const [label, value] of md.entries()) out[label.toString()] = conv(value);
  return out;
}

export function txFeeLovelace(txHex) {
  const tx = core.Transaction.fromCbor(core.HexBlob(txHex.trim()));
  return tx.body().fee().toString();
}
