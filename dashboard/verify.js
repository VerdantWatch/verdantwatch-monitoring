// Browser + Node implementation of the vw-pfas-merkle-v1 hash scheme.
// Must match aggregator/common.py exactly:
//   canonical = JSON with sorted keys, no whitespace, UTF-8
//   leaf = SHA-256(0x00 || canonical)
//   node = SHA-256(0x01 || left || right); odd node promoted unchanged
(function (root) {
  "use strict";

  function canonicalJson(value) {
    if (value === null || typeof value !== "object") return JSON.stringify(value);
    if (Array.isArray(value)) return "[" + value.map(canonicalJson).join(",") + "]";
    const keys = Object.keys(value).sort();
    return "{" + keys.map((k) => JSON.stringify(k) + ":" + canonicalJson(value[k])).join(",") + "}";
  }

  function hex(buf) {
    return Array.from(new Uint8Array(buf)).map((b) => b.toString(16).padStart(2, "0")).join("");
  }

  function unhex(h) {
    const out = new Uint8Array(h.length / 2);
    for (let i = 0; i < out.length; i++) out[i] = parseInt(h.substr(i * 2, 2), 16);
    return out;
  }

  async function sha256(bytes) {
    const subtle = (root.crypto && root.crypto.subtle) || (typeof require !== "undefined" && null);
    return hex(await subtle.digest("SHA-256", bytes));
  }

  async function leafHash(record) {
    const body = new TextEncoder().encode(canonicalJson(record));
    const buf = new Uint8Array(body.length + 1);
    buf[0] = 0x00;
    buf.set(body, 1);
    return sha256(buf);
  }

  async function nodeHash(left, right) {
    const l = unhex(left), r = unhex(right);
    const buf = new Uint8Array(1 + l.length + r.length);
    buf[0] = 0x01;
    buf.set(l, 1);
    buf.set(r, 1 + l.length);
    return sha256(buf);
  }

  function compareRecords(a, b) {
    if (a.record_id < b.record_id) return -1;
    if (a.record_id > b.record_id) return 1;
    return 0;
  }

  async function sortedLeaves(records) {
    const withLeaf = [];
    for (const r of records) withLeaf.push({ record: r, leaf: await leafHash(r) });
    withLeaf.sort((a, b) => compareRecords(a.record, b.record) || (a.leaf < b.leaf ? -1 : a.leaf > b.leaf ? 1 : 0));
    return withLeaf;
  }

  async function merkleLevels(leaves) {
    if (!leaves.length) throw new Error("empty tree");
    const levels = [leaves.slice()];
    while (levels[levels.length - 1].length > 1) {
      const cur = levels[levels.length - 1];
      const next = [];
      for (let i = 0; i < cur.length; i += 2) {
        next.push(i + 1 < cur.length ? await nodeHash(cur[i], cur[i + 1]) : cur[i]);
      }
      levels.push(next);
    }
    return levels;
  }

  async function merkleProof(leaves, index) {
    const levels = await merkleLevels(leaves);
    const proof = [];
    let idx = index;
    for (let l = 0; l < levels.length - 1; l++) {
      const level = levels[l];
      if (idx % 2 === 0) {
        if (idx + 1 < level.length) proof.push({ position: "right", hash: level[idx + 1] });
      } else {
        proof.push({ position: "left", hash: level[idx - 1] });
      }
      idx = Math.floor(idx / 2);
    }
    return proof;
  }

  async function verifyProof(leaf, proof, expectedRoot) {
    let h = leaf;
    for (const step of proof) {
      if (step.position === "left") h = await nodeHash(step.hash, h);
      else if (step.position === "right") h = await nodeHash(h, step.hash);
      else return false;
    }
    return h === expectedRoot;
  }

  const api = { canonicalJson, leafHash, nodeHash, sortedLeaves, merkleLevels, merkleProof, verifyProof };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.VWVerify = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
