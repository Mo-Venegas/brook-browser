#!/usr/bin/env python3
"""Builds brook.html, the one-file app:  python build.py

Everything the page needs goes inside it (styles, fonts, scripts, the known-plugins table and the demo library),
so it works opened straight from the folder, offline, with no server and no network requests.

  src/shelf.html          the page and its script
  src/core.js, core.css   the data model (categories, DAW table, filters) and shared styles
  src/app-loader.js       picks what data to show: libraries saved in this browser, the demo, or nothing yet
  src/app.js, app.css     adding and removing libraries, the first-run screen
  theme/build.py          every colour, from three inputs per theme; fails on a contrast miss
  data/known_plugins.txt  plugins recognised by name, mapped to a category
  demo/demo_library.json  a made-up library (tests/make_demo.py)
"""
import base64, json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"

def known():
    out = {}
    for line in (ROOT / "data" / "known_plugins.txt").read_text("utf-8").splitlines():
        line = line.split("#")[0].strip()
        if "=" in line:
            pid, rest = [x.strip() for x in line.split("=", 1)]
            job, _, role = [x.strip() for x in rest.partition(";")]
            out[pid] = {"job": job, "role": role or None}
    return out

def js_data(name, value):
    return f"window.{name} = " + json.dumps(value, separators=(",", ":")).replace("</", "<\\/") + ";"

def main():
    if subprocess.run([sys.executable, str(ROOT / "theme" / "build.py")]).returncode:
        sys.exit("theme/build.py failed a contrast check; brook.html was not built.")
    tokens = (ROOT / "theme" / "out" / "tokens.css").read_text("utf-8")
    core_css = (SRC / "core.css").read_text("utf-8")
    for font in (SRC / "fonts").glob("*.woff2"):          # fonts go inside the page as data
        core_css = core_css.replace(f"url(fonts/{font.name})", "url(data:font/woff2;base64," + base64.b64encode(font.read_bytes()).decode() + ")")
    if "url(fonts/" in core_css:
        sys.exit("core.css names a font file that isn't in src/fonts.")
    page = (SRC / "shelf.html").read_text("utf-8")
    swaps = [
        ('<link rel="stylesheet" href="tokens.css">\n<link rel="stylesheet" href="core.css">',
         "<style>\n" + tokens + core_css + (SRC / "app.css").read_text("utf-8") + "</style>"),
        ('<script src="data.js"></script><script src="core.js"></script>',
         "<script>" + js_data("BROOK_KNOWN", known()) + "\n" + js_data("BROOK_DEMO", json.loads((ROOT / "demo" / "demo_library.json").read_text("utf-8"))) +
         "</script>\n<script>" + (SRC / "app-loader.js").read_text("utf-8") + "</script>\n<script>" + (SRC / "core.js").read_text("utf-8") + "</script>"),
        ("</script>\n</body>", "</script>\n<script>" + (SRC / "app.js").read_text("utf-8") + "</script>\n</body>"),
        ('<button class="btn" data-theme-pick="wine">Wine</button>', '<button class="btn" data-theme-pick="wine">Wine</button><button class="btn" data-theme-pick="paper">Paper</button>'),
        ("<title>Brook lab · Shelf</title>", "<title>Brook</title>"),
        ('"brook.lab.shelf2"', '"brook.shelf.1"'),
    ]
    for old, new in swaps:
        if page.count(old) < 1:
            sys.exit(f"build.py: src/shelf.html no longer contains {old[:50]!r}; update the swap list.")
        page = page.replace(old, new)
    if re.search(r'(src|href)="(?!#|data:)[^"]+"', page.split("<body>")[0]):
        sys.exit("build.py: the page head still links to an outside file.")
    out = ROOT / "brook.html"
    out.write_text(page, "utf-8")
    print(f"{out.name}: {out.stat().st_size // 1024} KB, self-contained")

if __name__ == "__main__":
    main()
