/* Brook lab: the data model every concept page shares.
   Pages differ in layout and look; what a plugin IS, what it loads in, and how
   filter text is read live here so the concepts can be compared fairly. */
"use strict";
const B = (() => {
  const D = window.BROOK_DATA;
  const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
  const $ = (sel, root) => (root || document).querySelector(sel);

  /* ---- jobs: one short list instead of loose tags ---- */
  const JOBS = [
    ["synth", "Synth", "instrument"], ["sampler", "Sampler", "instrument"], ["drums", "Drums", "instrument"],
    ["acoustic", "Acoustic & Keys", "instrument"],
    ["eq", "EQ", "effect"], ["filter", "Filter", "effect"], ["dynamics", "Dynamics", "effect"],
    ["distortion", "Distortion", "effect"], ["reverb", "Reverb", "effect"], ["delay", "Delay", "effect"],
    ["modulation", "Modulation", "effect"], ["pitch", "Pitch & Vocal", "effect"], ["multifx", "Multi-Effect", "effect"],
    ["utility", "Utility", "effect"], ["metering", "Metering", "effect"],
    ["control", "Control & Routing", "both"], ["visual", "Visual & Notes", "both"], ["", "Not Sorted Yet", "both"],
  ].map(([id, label, kind]) => ({id, label, kind}));
  const JOB = Object.fromEntries(JOBS.map(j => [j.id, j]));
  /* what the plugin's own data or FL's folders call things -> our jobs. null = too vague to use. */
  const RAW_TO_JOB = {"synth classic": "synth", "synth special": "synth", "drum": "drums", "sampler": "sampler",
    "controller": "control", "patcher": "control", "midi": "control", "visual": "visual", "dynamics": "dynamics",
    "distortion": "distortion", "filter": "filter", "flanger": "modulation", "gain": "utility", "reverb": "reverb",
    "delay": "delay", "eq": "eq", "modulation": "modulation", "tools": "utility", "pitch shift": "pitch",
    "analyzer": "metering", "analysis": "metering", "mastering": "dynamics", "restoration": "utility",
    "synth": "synth", "misc": null, "spatial": null, "delay reverb": null, "generator": null};

  /* ---- DAWs: which plugin formats each one loads, per operating system ----
     sure:true = checked against the maker's documentation in Nov 2026; otherwise from general knowledge. */
  const DAWS = [
    {id: "fl", name: "FL Studio", short: "FL", sure: true, note: "2024.1 or newer for CLAP. 32-bit plugins run bridged.",
      Windows: {f: ["FL", "VST2", "VST3", "CLAP"], bits: [32, 64]}, macOS: {f: ["FL", "VST2", "VST3", "CLAP", "AU"], bits: [64]}},
    {id: "live", name: "Ableton Live", short: "Li", note: "No CLAP. 64-bit only.",
      Windows: {f: ["VST2", "VST3"], bits: [64]}, macOS: {f: ["VST2", "VST3", "AU"], bits: [64]}},
    {id: "logic", name: "Logic Pro", short: "Lo", note: "Mac only, and Audio Units only.", macOS: {f: ["AU"], bits: [64]}},
    {id: "lmms", name: "LMMS", short: "LM", note: "VST2 only in the 1.2 release (plus LADSPA, which Brook doesn't scan). No VST3 or CLAP.",
      Windows: {f: ["VST2"], bits: [32, 64]}, Linux: {f: ["VST2"], bits: [32, 64]}, macOS: {f: [], bits: [64]}},
    {id: "reaper", name: "REAPER", short: "Re", note: "32-bit plugins run bridged.",
      Windows: {f: ["VST2", "VST3", "CLAP"], bits: [32, 64]}, macOS: {f: ["VST2", "VST3", "CLAP", "AU"], bits: [64]},
      Linux: {f: ["VST2", "VST3", "CLAP", "LV2"], bits: [64]}},
    {id: "bitwig", name: "Bitwig Studio", short: "Bw", note: "32-bit plugins run bridged.",
      Windows: {f: ["VST2", "VST3", "CLAP"], bits: [32, 64]}, macOS: {f: ["VST2", "VST3", "CLAP"], bits: [64]},
      Linux: {f: ["VST2", "VST3", "CLAP"], bits: [64]}},
    {id: "s1", name: "Studio One", short: "S1", note: "CLAP from version 7 (now Fender Studio Pro). 64-bit only.",
      Windows: {f: ["VST2", "VST3", "CLAP"], bits: [64]}, macOS: {f: ["VST2", "VST3", "CLAP", "AU"], bits: [64]}},
    {id: "cubase", name: "Cubase", short: "Cu", note: "Steinberg is phasing VST2 out; counted here as VST3 only. 64-bit only.",
      Windows: {f: ["VST3"], bits: [64]}, macOS: {f: ["VST3"], bits: [64]}},
    {id: "waveform", name: "Waveform", short: "Wf", note: "CLAP support not confirmed, so not counted.",
      Windows: {f: ["VST2", "VST3"], bits: [64]}, macOS: {f: ["VST2", "VST3", "AU"], bits: [64]}, Linux: {f: ["VST2", "VST3"], bits: [64]}},
  ];
  const DAW = Object.fromEntries(DAWS.map(d => [d.id, d]));

  /* ---- installers: does the maker ship a manager app? A built-in table, by maker. ---- */
  const MANAGERS = {"spitfire audio": "Spitfire Audio app", "native instruments": "Native Access", "izotope": "iZotope Product Portal",
    "kilohearts": "Kilohearts Installer", "softube": "Softube Central", "splice": "Splice app", "arturia": "Arturia Software Center",
    "waves": "Waves Central", "plugin alliance": "PA Installation Manager", "universal audio": "UA Connect", "ik multimedia": "IK Product Manager",
    "toontrack": "Toontrack Product Manager", "xln audio": "XLN Online Installer", "output": "Output Hub", "roland": "Roland Cloud Manager",
    "slate digital": "Slate Digital Connect", "eastwest": "EW Installation Center", "antares": "Antares Central"};
  const OWN = ["venn audio", "tal", "tokyo dawn labs", "socalabs", "michael willis", "valhalla dsp", "ample sound", "one small clue",
    "matt tytel", "dawesome", "surge synth team", "techivation", "tracktion", "omg-instruments", "camel audio", "chowdsp", "impulse record",
    "klanghelm", "decidedly", "digital suburban", "drumgizmo team", "vladislav goncharov", "agushardiman.tv", "manda audio", "thewavewarden",
    "denis tihanov", "xfer records", "plogue", "voxengo", "apisonic labs", "kv331 audio", "u-he", "vital audio", "youlean"];

  const MAKER_ALIAS = [[/^tal\b.*togu.*/i, "TAL"], [/^michael willis.*/i, "Michael Willis"], [/^plogue.*/i, "Plogue"],
    [/,?\s+(llc|inc\.?|ltd\.?|gmbh)$/i, ""]];
  const FORMAT_WORD = {FL: "FL native", VST2: "VST2", VST3: "VST3", CLAP: "CLAP", LV2: "LV2", AU: "Audio Unit"};
  const KIND_WORD = {instrument: "Instrument", effect: "Effect", unknown: "Type Not Known"};
  const SRC_WORD = {"known": "recognised by name (Claude, Nov 2026)", "vst3-moduleinfo": "the plugin's own VST3 data",
    "fl-database": "FL Studio's database", "fl-favourites-folder": "FL Studio's category folder", "fl-category-folder": "FL Studio's category folder",
    "vst3-binary-string": "text inside the VST3 file", "lv2-manifest": "the LV2 manifest", "file-properties": "the file's Windows properties"};

  const hostOS = Object.fromEntries(D.scans.map(s => [s.host, s.os === "Darwin" ? "macOS" : s.os]));

  function loadsIn(p, daw) {
    const via = new Set(), why = [];
    for (const l of p.locations) {
      const rule = daw[hostOS[l.host] || "Windows"];
      if (!rule) { why.push(`${daw.name} doesn't run on ${hostOS[l.host]}`); continue; }
      if (!rule.f.includes(l.format)) { why.push(`doesn't load ${FORMAT_WORD[l.format] || l.format}`); continue; }
      if (l.bitness && !rule.bits.includes(l.bitness)) { why.push(`no ${l.bitness}-bit plugins`); continue; }
      if (l.missing) { why.push("file missing"); continue; }
      via.add(l.format);
    }
    return {ok: via.size > 0, via: [...via], why: [...new Set(why)]};
  }

  const plugins = D.plugins.map(p => {
    let maker = (p.vendor || "").trim();
    for (const [re, to] of MAKER_ALIAS) maker = maker.replace(re, to);
    const mk = maker.toLowerCase();
    const k = (D.known || {})[p.id];
    let job = "", jobSrc = null;
    if (k && JOB[k.job]) { job = k.job; jobSrc = "known"; }
    else for (const t of p.tags) { const j = RAW_TO_JOB[t.tag]; if (j) { job = j; jobSrc = t.from; break; } }
    const works = {};
    for (const d of DAWS) works[d.id] = loadsIn(p, d);
    const installer = p.formats.includes("FL") && mk === "image-line" ? {type: "bundled", label: "Comes with FL Studio"}
      : mk === "image-line" ? {type: "bundled", label: "Comes with FL Studio"}
      : MANAGERS[mk] ? {type: "manager", label: MANAGERS[mk]}
      : OWN.includes(mk) ? {type: "own", label: "Own Installer"} : {type: "unknown", label: "Not Known"};
    const date = p.locations.reduce((m, l) => l.mtime && l.mtime > m ? l.mtime : m, "");
    const thumb = p.thumb && !/^data:image\//.test(p.thumb) ? (window.BROOK_THUMBS || "") + p.thumb : p.thumb || null;
    return Object.assign({}, p, {maker, job, jobSrc, role: k && k.role || null, works, thumb,
      worksList: DAWS.filter(d => works[d.id].ok).map(d => d.id), installer, date, year: date.slice(0, 4),
      hosts: [...new Set(p.locations.map(l => l.host))]});
  });
  const byId = Object.fromEntries(plugins.map(p => [p.id, p]));

  /* ---- facets: every way to slice the library. Pages pick which ones to show. ---- */
  const cmp = (a, b) => String(a).localeCompare(String(b), undefined, {sensitivity: "base", numeric: true});
  const FACETS = {
    name: {label: "Name", values: p => [p.name], text: v => v},
    maker: {label: "Maker", values: p => [p.maker], text: v => v || "Unknown Maker"},
    kind: {label: "Type", values: p => [p.kind], text: v => KIND_WORD[v] || v, order: ["instrument", "effect", "unknown"]},
    job: {label: "Category", values: p => [p.job], text: v => JOB[v].label, order: JOBS.map(j => j.id)},
    format: {label: "Format", values: p => p.formats, text: v => FORMAT_WORD[v] || v, short: v => v, order: ["FL", "VST3", "VST2", "CLAP", "LV2", "AU"]},
    works: {label: "Loads In", values: p => p.worksList, text: v => DAW[v].name, short: v => DAW[v].short, order: DAWS.map(d => d.id), all: true},
    installer: {label: "Installer", values: p => [p.installer.label], text: v => v,
      rank: v => v.startsWith("Comes with") ? 0 : v.startsWith("Own") ? 2 : v === "Not Known" ? 3 : 1},
    bits: {label: "Bits", values: p => p.bitness.map(String), text: v => v + "-bit", order: ["64", "32"]},
    year: {label: "Dated", values: p => [p.year], text: v => v || "No File Date"},
    machine: {label: "Machine", values: p => p.hosts, text: v => v},
  };
  for (const [id, f] of Object.entries(FACETS)) {
    f.id = id;
    f.sortValues = (vals, by) => vals.sort((a, b) => {
      if (by === "count") return b[1] - a[1] || cmp(f.text(a[0]), f.text(b[0]));
      if (f.order) return f.order.indexOf(a[0]) - f.order.indexOf(b[0]);
      if (f.rank) return f.rank(a[0]) - f.rank(b[0]) || cmp(a[0], b[0]);
      return (a[0] === "") - (b[0] === "") || cmp(f.text(a[0]), f.text(b[0]));
    });
  }
  function count(list, facet) {
    const m = new Map();
    if (facet.all && facet.order) facet.order.forEach(v => m.set(v, 0));
    for (const p of list) for (const v of facet.values(p)) m.set(v, (m.get(v) || 0) + 1);
    return [...m.entries()];
  }

  /* ---- filter text: the same little language in every box ----
     verb       contains "verb"          *verb      same thing (a leading star is fine)
     fab*       starts with "fab"        =OTT       exactly "OTT"
     !fruity    leave these out          a, b       either one                      */
  function pattern(str) {
    const terms = String(str || "").split(",").map(s => s.trim()).filter(Boolean);
    if (!terms.length) return null;
    const fns = terms.map(t => {
      const neg = t[0] === "!";
      if (neg) t = t.slice(1).trim();
      if (t[0] === "=") { const x = t.slice(1).trim().toLowerCase(); return {neg, f: s => s === x}; }
      t = t.toLowerCase();
      const lead = t.startsWith("*"), trail = t.endsWith("*");
      const core = t.replace(/^\*+|\*+$/g, "").split("*").map(x => x.replace(/[.+?^${}()|[\]\\]/g, "\\$&")).join(".*");
      const re = new RegExp((!lead && trail ? "^" : "") + core);
      return {neg, f: s => re.test(s)};
    }).filter(x => x.f);
    const pos = fns.filter(x => !x.neg), negs = fns.filter(x => x.neg);
    return values => {
      const vs = values.map(v => String(v).toLowerCase());
      return (!pos.length || pos.some(x => vs.some(x.f))) && !negs.some(x => vs.some(x.f));
    };
  }
  const PATTERN_HELP = `<b>verb</b> contains · <b>fab*</b> starts with · <b>=OTT</b> exactly · <b>!fruity</b> leave out · <b>a, b</b> either`;

  /* A filter state: {q, text:{facet: "pattern"}, picks:{facet: [values]}}. skip = a facet to ignore (for its own counts). */
  function makeTest(state, skip) {
    const tests = [];
    const q = pattern(state.q);
    if (q) tests.push(p => q([p.name, p.maker, JOB[p.job].label, p.role || "", ...p.formats]));
    for (const [id, str] of Object.entries(state.text || {})) {
      if (id === skip) continue;
      const pt = pattern(str), f = FACETS[id];
      if (pt) tests.push(p => pt(f.values(p).map(v => f.text(v)).concat(id === "job" && p.role ? [p.role] : [], f.short ? f.values(p).map(f.short) : [])));
    }
    for (const [id, vals] of Object.entries(state.picks || {})) {
      if (id === skip || !vals.length) continue;
      const f = FACETS[id];
      tests.push(p => { const mine = f.values(p); return vals.some(v => mine.includes(v)); });
    }
    return p => tests.every(t => t(p));
  }
  const activeCount = s => (s.q ? 1 : 0) + Object.values(s.text || {}).filter(Boolean).length + Object.values(s.picks || {}).filter(v => v.length).length;
  function togglePick(state, id, v) {
    const a = state.picks[id] || (state.picks[id] = []);
    const i = a.indexOf(v);
    i < 0 ? a.push(v) : a.splice(i, 1);
  }
  /* chips describing the active filters, each removable */
  function filterChips(state) {
    const out = [];
    if (state.q) out.push(`<button class="fchip" data-clear="q">Anything: ${esc(state.q)} ×</button>`);
    for (const [id, s] of Object.entries(state.text || {})) if (s) out.push(`<button class="fchip" data-clear="text:${id}">${esc(FACETS[id].label)}: ${esc(s)} ×</button>`);
    for (const [id, vals] of Object.entries(state.picks || {})) for (const v of vals)
      out.push(`<button class="fchip" data-clear="pick:${id}:${esc(v)}">${esc(FACETS[id].label)}: ${esc(FACETS[id].text(v))} ×</button>`);
    return out.join("");
  }
  function clearChip(state, key) {
    if (key === "q") state.q = "";
    else if (key.startsWith("text:")) state.text[key.slice(5)] = "";
    else { const [, id, ...v] = key.split(":"); togglePick(state, id, v.join(":")); }
  }

  /* ---- small pieces of markup the pages share ---- */
  const disc = (p, cls) => `<i class="disc k-${p.kind} ${cls || ""}" aria-hidden="true"></i>`;
  const dawDots = p => `<span class="dots" aria-label="Loads in ${p.worksList.map(d => DAW[d].name).join(", ") || "none of the listed DAWs"}">${
    DAWS.map(d => `<i class="${p.works[d.id].ok ? "on" : ""}" title="${esc(d.name)}: ${p.works[d.id].ok ? "loads (" + p.works[d.id].via.join(", ") + ")" : "no"}"></i>`).join("")}</span>`;
  const fmtSlots = (p, order) => `<span class="slots">${order.map(f => `<i class="${p.formats.includes(f) ? "on" : ""}">${p.formats.includes(f) ? esc(f) : ""}</i>`).join("")}</span>`;
  const jobChip = p => p.job ? `<span class="job t-${p.jobSrc === "known" ? "known" : "exact"}" title="From ${esc(SRC_WORD[p.jobSrc] || p.jobSrc)}">${esc(JOB[p.job].label)}</span>` : `<span class="job none">Not Sorted</span>`;

  /* ---- the drawer: one plugin, in a fixed place, over the page (nothing behind it moves) ---- */
  let openId = null;
  function drawer(id) {
    let el = $("#drawer");
    if (!el) {
      document.body.insertAdjacentHTML("beforeend", `<aside id="drawer" class="drawer" hidden aria-label="Plugin details"></aside>`);
      el = $("#drawer");
      el.addEventListener("click", e => { if (e.target.closest("[data-close]")) drawer(null); });
      document.addEventListener("keydown", e => { if (e.key === "Escape" && openId) drawer(null); });
    }
    openId = id === openId ? null : id;
    document.querySelectorAll("[data-id]").forEach(n => n.classList.toggle("is-open", n.dataset.id === openId));
    const p = openId && byId[openId];
    el.hidden = !p;
    if (!p) return;
    const src = k => p.sources && p.sources[k] ? `<small>from ${esc(SRC_WORD[p.sources[k]] || p.sources[k])}</small>` : "";
    el.innerHTML = `
      <header><div class="d-head">${disc(p, "big")}<div><h2>${esc(p.name)}</h2><p>${esc(p.maker || "Unknown Maker")}</p></div></div>
        <button class="btn" data-close>Close</button></header>
      <div class="d-body">
        <dl>
          <dt>Type</dt><dd>${esc(KIND_WORD[p.kind])}${src("kind")}</dd>
          <dt>Category</dt><dd>${p.job ? esc(JOB[p.job].label) + (p.role ? " · " + esc(p.role) : "") : "Not Sorted Yet"}${p.jobSrc ? `<small>${esc(SRC_WORD[p.jobSrc] || p.jobSrc)}</small>` : ""}</dd>
          ${p.categories.length ? `<dt>It Calls Itself</dt><dd>${p.categories.map(c => `${esc(c.value)}<small>from ${esc(SRC_WORD[c.from] || c.from)}</small>`).join("")}</dd>` : ""}
          <dt>Installer</dt><dd>${esc(p.installer.label)}<small>${p.installer.type === "unknown" ? "this maker isn't in Brook's table yet" : (p.installer.type === "own" ? "no manager app; " : "") + "from Brook's table of makers, not detected on this machine"}</small></dd>
          <dt>Version</dt><dd>${esc(p.version || "not read")}${src("version")}</dd>
        </dl>
        <h3>Loads In</h3>
        <ul class="d-daws">${DAWS.map(d => { const w = p.works[d.id]; return `<li class="${w.ok ? "on" : ""}"><b>${esc(d.name)}</b>
          <span>${w.ok ? "yes, as " + w.via.map(f => FORMAT_WORD[f] || f).join(" or ") : "no: " + esc(w.why[0] || "nothing it can load")}</span></li>`; }).join("")}</ul>
        <p class="d-note">Worked out from each copy's format, bit depth and machine. The format table is partly from memory and should be checked against each DAW's manual before it's trusted.</p>
        <h3>Where It Lives (${p.locations.length})</h3>
        ${p.locations.map(l => `<div class="d-loc"><div><span class="badge">${esc(l.format)}</span>${l.bitness ? `<span class="badge${l.bitness === 32 ? " warn" : ""}">${l.bitness}-bit</span>` : ""}
          ${l.missing ? '<span class="badge warn">file missing</span>' : ""}<em>${esc(l.host)}</em></div>
          <code>${esc(l.path || "built into FL Studio")}</code>${l.mtime ? `<small>file dated ${esc(l.mtime)}${l.version ? " · version " + esc(l.version) : ""}</small>` : ""}</div>`).join("")}
      </div>`;
  }

  /* lab navigation, shared so the three pages feel like one set */
  const PAGES = [["shelf", "Shelf"], ["ledger", "1 · Ledger"], ["dig", "2 · Crates"], ["wall", "3 · Wall"]];
  function nav(current) {
    if (window.BROOK_APP) return window.BROOK_APP.nav();
    return `<nav class="labnav" aria-label="Design concepts"><a href="index.html">Lab</a>${PAGES.map(([id, label]) =>
      `<a href="${id}.html"${id === current ? ' aria-current="page"' : ""}>${label}</a>`).join("")}</nav>
      <a class="btn dl" href="../brook-v1.zip" download title="The scanner and the v1 viewer, as one zip">Download Brook</a>`;
  }
  /* ---- what the data is and how old: say what was checked, and what wasn't ----
     A folder that wasn't there, or an FL database that wasn't found, is shown as such: an empty result isn't proof of nothing. */
  const latest = Object.values(D.scans.reduce((m, s) => { const k = s.host; if (!m[k] || (s.finished || "") > (m[k].finished || "")) m[k] = s; return m; }, {}));
  const ageDays = s => s.finished ? Math.max(0, Math.floor((Date.now() - new Date(s.finished)) / 864e5)) : null;
  const ageWord = d => d == null ? "age not known" : d === 0 ? "today" : d === 1 ? "1 day old" : `${d} days old`;
  function dataChip() {
    if (!latest.length) return "";
    const oldest = Math.max(...latest.map(s => ageDays(s) ?? 999));
    const when = d => d == null ? "date not known" : d === 0 ? "today" : d === 1 ? "yesterday" : `${d} days ago`;
    const label = latest.length === 1 ? `Scanned ${when(ageDays(latest[0]))}` : `Oldest scan ${when(oldest)}`;
    return `<button class="btn datachip${oldest > 30 ? " old" : ""}" id="dataBtn" aria-expanded="false" aria-controls="dataBox" title="What was scanned, when, and what wasn't checked">${esc(label)}</button>`;
  }
  function dataBox() {
    return latest.map(s => {
      const roots = s.roots || [], seen = roots.filter(r => r.exists), absent = roots.filter(r => !r.exists);
      const d = s.finished ? new Date(s.finished) : null;
      return `<section class="scanbox"><h3>${esc(s.host)} <small>${esc(s.os)} · scanner ${esc(s.scanner)} · ${esc(s.mode || "quick")} scan</small></h3>
        <p>${d ? `Scanned ${esc(d.toLocaleDateString(undefined, {year: "numeric", month: "short", day: "numeric"}))}, ${esc(ageWord(ageDays(s)))}.` : "Scan date not recorded."}
          ${s.plugins != null ? `${s.plugins} plugins from ${s.files} files.` : ""}</p>
        <p class="${s.fl_database ? "" : "warnline"}">${s.fl_database ? "FL Studio's plugin database was read." : "FL Studio's plugin database wasn't found, so FL's own plugins aren't listed. That doesn't mean there are none: point the scanner at it with --fl-db."}</p>
        <h4>Folders Checked (${seen.length})</h4><ul>${seen.map(r => `<li><code>${esc(r.path)}</code><span>${r.found}</span></li>`).join("") || "<li>none</li>"}</ul>
        ${absent.length ? `<h4>Not on This Machine (${absent.length})</h4><ul class="dim">${absent.map(r => `<li><code>${esc(r.path)}</code></li>`).join("")}</ul>` : ""}
        <p class="hint">Plugins kept anywhere else weren't looked for. To add a folder, run the scanner once with --add and the folder's path.</p>
        ${window.BROOK_APP ? `<p><button class="btn" data-drop-host="${esc(s.host)}">${D.demo ? "Close the Demo" : "Remove " + esc(s.host)}</button></p>` : ""}</section>`;
    }).join("");
  }
  const summary = () => `${plugins.length} plugins on ${Object.keys(hostOS).join(", ")}`;

  return {D, esc, $, JOBS, JOB, DAWS, DAW, FACETS, FORMAT_WORD, KIND_WORD, SRC_WORD, plugins, byId, count, cmp, pattern, PATTERN_HELP,
    makeTest, activeCount, togglePick, filterChips, clearChip, disc, dawDots, fmtSlots, jobChip, drawer, nav, summary, dataChip, dataBox,
    get openId() { return openId; }};
})();
