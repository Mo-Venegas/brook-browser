/* Brook app: adding and removing libraries, the first-run screen, and the demo. Runs after the page script. */
"use strict";
(() => {
  const {KEY, DEMO, libs, demo, empty} = window.BROOK_STORE;
  const $ = id => document.getElementById(id), esc = B.esc;
  const save = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch (e) { return false; } };
  document.body.insertAdjacentHTML("beforeend", `<div class="toast" id="toast" role="status" aria-live="polite" hidden></div>`);
  const say = (msg, bad) => { const t = $("toast"); t.innerHTML = msg; t.classList.toggle("bad", !!bad); t.hidden = false; clearTimeout(say.t); say.t = setTimeout(() => { t.hidden = true; }, 9000); };

  /* A library file is checked before it's kept. Anything else is refused with the reason. */
  function check(lib) {
    if (!lib || typeof lib !== "object") return "it isn't a library file";
    if (lib.app !== "brook") return "it wasn't written by Brook's scanner";
    if (lib.schema !== 1) return `it uses library format ${esc(lib.schema)}, and this page reads format 1`;
    if (!Array.isArray(lib.scans) || !lib.scans.length || !lib.scans.every(s => s && typeof s.host === "string" && s.host)) return "its scan details are missing";
    if (!Array.isArray(lib.plugins)) return "it has no plugin list";
    const bad = lib.plugins.findIndex(p => !p || typeof p.id !== "string" || typeof p.name !== "string" || !Array.isArray(p.locations) ||
      !Array.isArray(p.formats) || !Array.isArray(p.tags) || !Array.isArray(p.categories) || !Array.isArray(p.bitness));
    if (bad >= 0) return `plugin ${bad + 1} in it is incomplete`;
    return null;
  }

  async function add(files) {
    const good = [], refused = [];
    for (const f of files) {
      let lib = null;
      try { lib = JSON.parse(await f.text()); } catch (e) { refused.push(`${esc(f.name)}: it isn't valid JSON`); continue; }
      const why = check(lib);
      why ? refused.push(`${esc(f.name)}: ${why}`) : good.push(lib);
    }
    if (!good.length) return say(`Nothing added. ${refused.join("; ")}.`, true);
    let next = libs.slice();
    for (const lib of good) {                     // a new scan of a machine replaces that machine's old one, and nothing else
      const hosts = lib.scans.map(s => s.host);
      next = next.filter(l => !l.scans.some(s => hosts.includes(s.host)));
      next.push(lib);
    }
    if (!save(KEY, next)) return say("This browser's storage is full, so the library wasn't kept. Remove a machine you no longer use, or use another browser.", true);
    save(DEMO, false);
    try { sessionStorage.setItem("brook.added", JSON.stringify({n: good.length, refused})); } catch (e) {}
    location.reload();
  }

  function dropHost(host) {
    if (demo) save(DEMO, false);
    else save(KEY, libs.filter(l => !l.scans.some(s => s.host === host)));
    location.reload();
  }

  document.addEventListener("click", e => {
    const t = e.target.closest("#addLib,[data-add-lib],[data-try-demo],[data-drop-host]");
    if (!t) return;
    if (t.dataset.dropHost) return dropHost(t.dataset.dropHost);
    if ("tryDemo" in t.dataset) { save(DEMO, true); return location.reload(); }
    $("libFile").click();
  });
  document.addEventListener("change", e => { if (e.target.id === "libFile" && e.target.files.length) add([...e.target.files]); });
  document.addEventListener("dragover", e => { if ([...e.dataTransfer.types].includes("Files")) { e.preventDefault(); document.body.classList.add("dropping"); } });
  document.addEventListener("dragleave", e => { if (!e.relatedTarget) document.body.classList.remove("dropping"); });
  document.addEventListener("drop", e => { document.body.classList.remove("dropping"); if (e.dataTransfer.files.length) { e.preventDefault(); add([...e.dataTransfer.files]); } });

  if (demo && $("dataBtn")) $("dataBtn").textContent = "Demo Library";
  try {
    const done = JSON.parse(sessionStorage.getItem("brook.added")); sessionStorage.removeItem("brook.added");
    if (done) say(`Added ${done.n} ${done.n === 1 ? "library" : "libraries"}: ${B.plugins.length} plugins in all.${done.refused.length ? " Not added: " + done.refused.join("; ") + "." : ""}`, done.refused.length > 0);
  } catch (e) {}

  if (empty) {
    document.querySelector(".floor").hidden = true;
    document.getElementById("mode").hidden = document.getElementById("q").hidden = true;
    document.querySelector(".floor").insertAdjacentHTML("afterend", `<section class="welcome">
      <h2>Every Plugin You Own, on One Shelf</h2>
      <p>Brook finds the audio plugins on your computer (VST2, VST3, CLAP, LV2, Audio Units and FL Studio's own) and lets you browse them by type, category, maker, format and which DAWs can load them.</p>
      <ol>
        <li><b>Run the scanner</b> from this folder: double-click <code>Scan (Windows).bat</code>, or run <code>sh scan.sh</code> on macOS or Linux. It only reads files and never runs a plugin.</li>
        <li><b>Add the library file</b> it writes, <code>libraries/brook_library_&lt;computer&gt;.json</code>. Do the same on each computer you use.</li>
      </ol>
      <div class="row"><button class="btn pri" data-add-lib>Add Library File</button><button class="btn" data-try-demo>Try the Demo</button></div>
      <p class="hint">You can also drop the file anywhere on this page. Everything stays in this browser; nothing is sent anywhere.</p>
    </section>`);
  }
})();
