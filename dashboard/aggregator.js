/* VerdantWatch PFAS aggregator dashboard (static prototype). */
(function () {
  "use strict";

  const SNAPSHOT = "2027-01-01";
  const BASE = "../data/snapshots/" + SNAPSHOT + "/";
  const KEY_ANALYTES = ["PFOA", "PFOS", "PFHxS", "PFNA", "HFPO-DA", "PFBS"];
  // Screening levels in ng/L (ppt). EPA 2024 MCLs; compliance uses running annual averages.
  const LEVELS = {
    PFOA: { value: 4.0, label: "EPA MCL 4.0" },
    PFOS: { value: 4.0, label: "EPA MCL 4.0" },
    PFHxS: { value: 10.0, label: "EPA MCL 10 (proposed rescission)" },
    PFNA: { value: 10.0, label: "EPA MCL 10 (proposed rescission)" },
    "HFPO-DA": { value: 10.0, label: "EPA MCL 10 (proposed rescission)" },
  };
  const FACILITY = { WL: "well (raw)", TP: "treatment plant", IN: "intake", RS: "reservoir" };

  let records = [];
  let manifest = null;
  let leaves = [];

  async function loadJson(name) {
    const res = await fetch(BASE + name);
    if (!res.ok) throw new Error(name + ": HTTP " + res.status);
    if (name.endsWith(".gz")) {
      if (typeof DecompressionStream === "undefined") throw new Error("This browser cannot decompress .gz files");
      const stream = res.body.pipeThrough(new DecompressionStream("gzip"));
      return JSON.parse(await new Response(stream).text());
    }
    return res.json();
  }

  function el(tag, text, cls) {
    const e = document.createElement(tag);
    if (text !== undefined) e.textContent = text;
    if (cls) e.className = cls;
    return e;
  }

  function fmt(r) {
    if (r.qualifier === "<") return "<" + (r.reporting_limit ?? r.result ?? "?");
    return r.result ?? "";
  }

  function isOver(r) {
    const lvl = LEVELS[r.analyte];
    return lvl && r.qualifier === "=" && r.result !== null && parseFloat(r.result) >= lvl.value;
  }

  function pointKey(r) { return r.system_id + "|" + r.source_id + "|" + r.source_name; }

  function renderMeta(rootOk) {
    const dl = document.getElementById("snapshot-meta");
    const rows = [
      ["Snapshot", manifest.snapshot],
      ["Generated (UTC)", manifest.generated_at],
      ["Records", String(manifest.record_count)],
      ["Merkle root", manifest.merkle_root],
      ["Root recomputed in browser", rootOk ? "matches manifest" : "DOES NOT MATCH"],
      ["Sources", manifest.sources.map((s) => s.key + " (" + s.coverage + ")").join("; ")],
      ["Cardano anchor", manifest.anchor ? manifest.anchor.status : "not anchored"],
    ];
    const anchor = manifest.anchor;
    const hasTx = !!anchor && /^[0-9a-f]{64}$/.test(anchor.tx_hash || "");
    if (hasTx) {
      rows.push(["Anchor transaction", anchor.tx_hash]);
      rows.push(["Metadata label", String(anchor.metadata_label)]);
      rows.push(["Anchored at (UTC)", anchor.anchored_at || "unknown"]);
    }
    dl.innerHTML = "";
    for (const [k, v] of rows) { dl.appendChild(el("dt", k)); dl.appendChild(el("dd", v)); }

    for (const id of ["snapshot-anchor", "verify-anchor"]) {
      const p = document.getElementById(id);
      p.textContent = "";
      p.appendChild(el("strong", "Cardano anchor: "));
      p.appendChild(document.createTextNode((anchor ? anchor.status : "not anchored") + ". "));
      if (hasTx && (anchor.network === "preprod" || anchor.network === "cardano-preprod")) {
        p.appendChild(el("code", anchor.tx_hash));
        p.appendChild(document.createTextNode(" — "));
        const links = [
          ["View on Cexplorer (preprod)", "https://preprod.cexplorer.io/tx/" + anchor.tx_hash],
          ["View on CardanoScan (preprod)", "https://preprod.cardanoscan.io/transaction/" + anchor.tx_hash],
        ];
        links.forEach(([label, href], i) => {
          if (i) p.appendChild(document.createTextNode(" | "));
          const a = el("a", label);
          a.href = href;
          a.target = "_blank";
          a.rel = "noopener noreferrer";
          p.appendChild(a);
        });
        p.appendChild(el("span", " Verify on chain: open the transaction and compare the root under metadata label " +
          anchor.metadata_label + " with the Merkle root above (" + manifest.merkle_root +
          "). A matching root shows the snapshot has not changed since it was anchored. Preprod is a test network."));
      }
    }
  }

  function latestPerPoint() {
    const latestDate = new Map();
    for (const r of records) {
      const k = pointKey(r);
      if (!latestDate.has(k) || r.sample_date > latestDate.get(k)) latestDate.set(k, r.sample_date);
    }
    const out = new Map();
    for (const r of records) {
      const k = pointKey(r);
      if (r.sample_date !== latestDate.get(k)) continue;
      if (!out.has(k)) out.set(k, { key: k, system: r.system_name, point: r.source_name, type: r.facility_type, date: r.sample_date, vals: {} });
      const cur = out.get(k).vals[r.analyte];
      // if duplicates exist on the same day, keep the detected / higher value
      if (!cur || (cur.qualifier === "<" && r.qualifier === "=") || (cur.qualifier === r.qualifier && parseFloat(r.result || 0) > parseFloat(cur.result || 0))) {
        out.get(k).vals[r.analyte] = r;
      }
    }
    return Array.from(out.values()).sort((a, b) => a.system.localeCompare(b.system) || a.point.localeCompare(b.point));
  }

  function renderLatest() {
    const t = document.getElementById("latest-table");
    const head = el("tr");
    ["System", "Sampling point", "Type", "Latest sample"].concat(KEY_ANALYTES).forEach((h) => head.appendChild(el("th", h)));
    t.appendChild(head);
    for (const p of latestPerPoint()) {
      const tr = el("tr");
      tr.appendChild(el("td", p.system));
      tr.appendChild(el("td", p.point));
      tr.appendChild(el("td", FACILITY[p.type] || p.type));
      tr.appendChild(el("td", p.date));
      for (const a of KEY_ANALYTES) {
        const r = p.vals[a];
        const td = el("td", r ? fmt(r) : "n/a", "num");
        if (r && r.qualifier === "<") td.classList.add("nd");
        if (r && isOver(r)) { td.classList.add("over"); td.title = "At or above " + LEVELS[a].label + " (single sample, screening only)"; }
        tr.appendChild(td);
      }
      t.appendChild(tr);
    }
    const note = el("caption", "Red = single sample at or above the EPA 2024 MCL for that analyte. Screening comparison only.");
    t.appendChild(note);
  }

  function points() {
    const m = new Map();
    for (const r of records) if (!m.has(pointKey(r))) m.set(pointKey(r), r.system_name + " / " + r.source_name + " (" + (FACILITY[r.facility_type] || r.facility_type) + ")");
    return Array.from(m.entries()).sort((a, b) => a[1].localeCompare(b[1]));
  }

  function fillSelects() {
    const ps = document.getElementById("point-select");
    for (const [k, label] of points()) { const o = el("option", label); o.value = k; ps.appendChild(o); }
    const as = document.getElementById("analyte-select");
    const analytes = Array.from(new Set(records.map((r) => r.analyte))).sort();
    for (const a of KEY_ANALYTES.concat(analytes.filter((x) => !KEY_ANALYTES.includes(x)))) { const o = el("option", a); o.value = a; as.appendChild(o); }
    ps.addEventListener("change", renderHistory);
    as.addEventListener("change", renderHistory);
    const def = points().find(([, label]) => label.includes("WELL 08"));
    if (def) ps.value = def[0];
  }

  function historyRows() {
    const k = document.getElementById("point-select").value;
    const a = document.getElementById("analyte-select").value;
    return records.filter((r) => pointKey(r) === k && r.analyte === a).sort((x, y) => (x.sample_date + x.sample_time).localeCompare(y.sample_date + y.sample_time));
  }

  function renderHistory() {
    const rows = historyRows();
    const a = document.getElementById("analyte-select").value;
    const t = document.getElementById("history-table");
    t.innerHTML = "";
    const head = el("tr");
    ["Sample date", "Analyte", "Result (ng/L)", "Reporting limit", "Method", "Lab", "Source file", "Record ID"].forEach((h) => head.appendChild(el("th", h)));
    t.appendChild(head);
    for (const r of rows.slice().reverse()) {
      const tr = el("tr");
      tr.appendChild(el("td", r.sample_date));
      tr.appendChild(el("td", r.analyte));
      const td = el("td", fmt(r), "num");
      if (r.qualifier === "<") td.classList.add("nd");
      if (isOver(r)) td.classList.add("over");
      tr.appendChild(td);
      tr.appendChild(el("td", r.reporting_limit ?? "not recorded", "num"));
      tr.appendChild(el("td", r.method || "not recorded"));
      tr.appendChild(el("td", r.lab_name));
      tr.appendChild(el("td", r.source_file));
      const id = el("td", r.record_id);
      id.style.cursor = "pointer";
      id.title = "Click to verify this record";
      id.addEventListener("click", () => { document.getElementById("record-select").value = r.record_id; verifySelected(false); });
      tr.appendChild(id);
      t.appendChild(tr);
    }
    drawChart(rows, a);
  }

  function drawChart(rows, analyte) {
    const c = document.getElementById("chart");
    const ctx = c.getContext("2d");
    const W = c.width, H = c.height, pad = { l: 55, r: 20, t: 20, b: 45 };
    ctx.clearRect(0, 0, W, H);
    if (!rows.length) { ctx.fillStyle = "#5b6b62"; ctx.fillText("No results for this selection.", pad.l, 40); return; }
    const xs = rows.map((r) => Date.parse(r.sample_date));
    const lvl = LEVELS[analyte];
    const vals = rows.map((r) => (r.qualifier === "=" && r.result !== null ? parseFloat(r.result) : 0));
    const xmin = Math.min(...xs), xmax = Math.max(...xs);
    const ymax = Math.max(1, ...vals, lvl ? lvl.value : 0) * 1.15;
    const X = (x) => pad.l + (xmax === xmin ? 0.5 : (x - xmin) / (xmax - xmin)) * (W - pad.l - pad.r);
    const Y = (y) => H - pad.b - (y / ymax) * (H - pad.t - pad.b);
    ctx.strokeStyle = "#9fb0a6"; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(pad.l, pad.t); ctx.lineTo(pad.l, H - pad.b); ctx.lineTo(W - pad.r, H - pad.b); ctx.stroke();
    ctx.fillStyle = "#5b6b62"; ctx.font = "12px system-ui, sans-serif";
    for (let i = 0; i <= 4; i++) {
      const v = (ymax * i) / 4;
      ctx.fillText(v.toFixed(1), 8, Y(v) + 4);
      ctx.strokeStyle = "#eef3ef"; ctx.beginPath(); ctx.moveTo(pad.l, Y(v)); ctx.lineTo(W - pad.r, Y(v)); ctx.stroke();
    }
    const years = new Set();
    for (const x of xs) {
      const y = new Date(x).getUTCFullYear();
      if (!years.has(y)) { years.add(y); ctx.fillStyle = "#5b6b62"; ctx.fillText(String(y), X(Date.UTC(y, 0, 1) < xmin ? xmin : Date.UTC(y, 0, 1)) - 10, H - pad.b + 18); }
    }
    if (lvl) {
      ctx.strokeStyle = "#a3201a"; ctx.setLineDash([6, 4]);
      ctx.beginPath(); ctx.moveTo(pad.l, Y(lvl.value)); ctx.lineTo(W - pad.r, Y(lvl.value)); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = "#a3201a"; ctx.fillText(lvl.label + " ppt", W - pad.r - 190, Y(lvl.value) - 5);
    }
    ctx.strokeStyle = "#1f7a4d"; ctx.lineWidth = 1.5; ctx.beginPath();
    let started = false;
    rows.forEach((r, i) => {
      if (r.qualifier !== "=") return;
      const px = X(xs[i]), py = Y(parseFloat(r.result));
      if (!started) { ctx.moveTo(px, py); started = true; } else ctx.lineTo(px, py);
    });
    ctx.stroke();
    rows.forEach((r, i) => {
      const px = X(xs[i]);
      if (r.qualifier === "=") {
        ctx.fillStyle = lvl && parseFloat(r.result) >= lvl.value ? "#a3201a" : "#1f7a4d";
        ctx.beginPath(); ctx.arc(px, Y(parseFloat(r.result)), 3.5, 0, Math.PI * 2); ctx.fill();
      } else {
        ctx.strokeStyle = "#8a9a90"; ctx.lineWidth = 1;
        const py = Y(0);
        ctx.beginPath(); ctx.moveTo(px - 3, py - 3); ctx.lineTo(px + 3, py + 3); ctx.moveTo(px + 3, py - 3); ctx.lineTo(px - 3, py + 3); ctx.stroke();
      }
    });
    ctx.fillStyle = "#5b6b62";
    ctx.fillText(analyte + " in ng/L (ppt). Circles = detections, grey x = non-detect (plotted at 0).", pad.l, H - 8);
  }

  function fillRecordSelect() {
    const sel = document.getElementById("record-select");
    for (const r of records) {
      const o = el("option", r.sample_date + " | " + r.system_name + " / " + r.source_name + " | " + r.analyte + " " + fmt(r));
      o.value = r.record_id;
      sel.appendChild(o);
    }
    const pick = records.find((r) => r.system_id === "CA0110008" && r.analyte === "PFOS" && r.sample_date === "2019-05-22" && r.source_name.startsWith("WELL 08"));
    if (pick) sel.value = pick.record_id;
  }

  async function verifySelected(tamper) {
    const out = document.getElementById("verify-out");
    const id = document.getElementById("record-select").value;
    const idx = leaves.findIndex((x) => x.record.record_id === id);
    if (idx < 0) { out.textContent = "Record not found."; return; }
    const original = leaves[idx].record;
    const record = tamper ? Object.assign({}, original, { result: original.result === null ? "99" : String(parseFloat(original.result) + 1), qualifier: "=" }) : original;
    const leaf = await VWVerify.leafHash(record);
    const proof = await VWVerify.merkleProof(leaves.map((x) => x.leaf), idx);
    const ok = await VWVerify.verifyProof(leaf, proof, manifest.merkle_root);
    const lines = [
      "record_id:        " + id,
      tamper ? "TAMPER TEST:      record edited in the browser before hashing" : "record:           as published in the snapshot",
      "canonical JSON:   " + VWVerify.canonicalJson(record),
      "leaf hash:        " + leaf,
      "stored leaf hash: " + leaves[idx].leaf + (leaf === leaves[idx].leaf ? "  (match)" : "  (DIFFERENT)"),
      "proof steps:      " + proof.length,
      "manifest root:    " + manifest.merkle_root,
      "result:           " + (ok ? "VERIFIED: record is included in this snapshot" : "FAILED: record does not match the snapshot"),
      "Cardano anchor:   " + (manifest.anchor ? manifest.anchor.status + (manifest.anchor.tx_hash ? " (" + manifest.anchor.tx_hash + ")" : "") : "not anchored"),
    ];
    out.textContent = lines.join("\n");
    out.dataset.verified = ok ? "true" : "false";
  }

  async function main() {
    const note = document.getElementById("load-note");
    try {
      manifest = await loadJson("manifest.json");
      records = await loadJson("pfas_normalized.json.gz");
    } catch (e) {
      note.textContent = "Could not load snapshot data (" + e.message + "). Serve the repository root over HTTP, e.g. python3 -m http.server, then open /dashboard/aggregator.html.";
      return;
    }
    leaves = await VWVerify.sortedLeaves(records);
    const levels = await VWVerify.merkleLevels(leaves.map((x) => x.leaf));
    const root = levels[levels.length - 1][0];
    const rootOk = root === manifest.merkle_root && records.length === manifest.record_count;
    renderMeta(rootOk);
    note.textContent = "Loaded " + records.length + " normalized records.";
    renderLatest();
    fillSelects();
    renderHistory();
    fillRecordSelect();
    document.getElementById("verify-btn").addEventListener("click", () => verifySelected(false));
    document.getElementById("tamper-btn").addEventListener("click", () => verifySelected(true));
    window.VW_DASHBOARD_READY = true;
    window.VW_DASHBOARD_ROOT_OK = rootOk;
  }

  main();
})();
