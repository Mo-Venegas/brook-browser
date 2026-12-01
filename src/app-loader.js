/* Brook app: decides what data the page shows, before the model (core.js) reads it.
   Libraries the user added are kept in this browser (localStorage), one entry per scanned machine.
   A library file is untrusted input: it is checked here and every value is escaped where it is drawn. */
"use strict";
(() => {
  const KEY = "brook.libraries.1", DEMO = "brook.demo.1";
  const read = k => { try { return JSON.parse(localStorage.getItem(k)); } catch (e) { return null; } };

  /* Repairs for files from early scanners, so old scans don't need redoing (same rules as the lab build). */
  function clean(lib) {
    for (const p of lib.plugins) {
      const seen = new Set(), locs = [];
      for (const l of p.locations || []) {
        let path = l.path || "";
        const m = /\.vst3[\\/]contents[\\/]/i.exec(path);
        if (m) path = path.slice(0, m.index + 5);
        const key = [l.host, l.format, path.toLowerCase()].join("|");
        if (seen.has(key)) continue;
        seen.add(key);
        if (path.startsWith("%") || !path) delete l.missing;
        l.path = path || null;
        locs.push(l);
      }
      p.locations = locs;
      if (p.fl) p.fl.favourite = false;
    }
    return lib;
  }

  /* Several machines' libraries become one list: a plugin found on two machines is one record with both locations. */
  function merge(libs) {
    const plugins = new Map(), scans = [];
    for (const lib of libs) {
      scans.push(...lib.scans);
      for (const p of lib.plugins) {
        const cur = plugins.get(p.id);
        if (!cur) { plugins.set(p.id, JSON.parse(JSON.stringify(p))); continue; }
        cur.locations.push(...p.locations);
        const tags = new Set(cur.tags.map(t => t.tag));
        cur.tags.push(...p.tags.filter(t => !tags.has(t.tag)));
        cur.categories.push(...p.categories.filter(c => !cur.categories.some(x => x.value === c.value)));
        cur.formats = [...new Set([...cur.formats, ...p.formats])].sort();
        cur.bitness = [...new Set([...cur.bitness, ...p.bitness])].sort();
        for (const k of ["vendor", "version", "thumb"]) cur[k] = cur[k] || p[k];
        if (cur.kind === "unknown") cur.kind = p.kind;
      }
    }
    return {scans, plugins: [...plugins.values()]};
  }

  let libs = read(KEY) || [], demo = !libs.length && read(DEMO) === true;
  let data = {scans: [], plugins: []};
  if (demo) {
    data = JSON.parse(JSON.stringify(window.BROOK_DEMO));
    const twoDaysAgo = new Date(Date.now() - 2 * 864e5).toISOString().slice(0, 19);   // the demo is always "recent"
    data.scans.forEach(s => { s.started = s.finished = twoDaysAgo; });
  } else if (libs.length) {
    try { data = merge(libs.map(clean)); } catch (e) { console.warn("Brook: a saved library couldn't be read", e); }
  }
  window.BROOK_DATA = Object.assign(data, {known: window.BROOK_KNOWN || {}, demo});
  window.BROOK_THUMBS = "libraries/";        // pictures sit beside the library files, in libraries/thumbs_<machine>/
  window.BROOK_STORE = {KEY, DEMO, libs, demo, empty: !demo && !data.plugins.length};
})();

/* The masthead's right-hand controls in the app (the lab shows its page links there instead). */
window.BROOK_APP = {
  nav: () => `<button class="btn dl" id="addLib" title="Add the brook_library_(computer).json file the scanner wrote">Add Library</button>
    <input type="file" id="libFile" accept=".json,application/json" multiple hidden>`,
};
