#!/usr/bin/env python3
"""The app in a real browser:  python tests/app_test.py [--shots]

Opens brook.html straight from the folder (file://), the way people will, and uses it: first run, the demo,
filters, the three modes, the details panel, themes, adding a real scan, refusing a bad file, and phone width.
Fails on any console error or any network request. --shots also saves the README screenshots to media/.

Needs Playwright for Python and its Chromium:  pip install playwright && playwright install chromium
"""
import json, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
PAGE = (ROOT / "brook.html").as_uri()
SHOTS = ROOT / "media"
HOST = "brook-app-test"           # its files in libraries/ are removed at the end
fails, errors, requests = [], [], []

def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + (f"  [{detail}]" if detail else ""))
    if not ok:
        fails.append(name)

def fixture_scan():
    tmp = Path(tempfile.mkdtemp()); fx = tmp / "fx"
    subprocess.run([sys.executable, str(ROOT / "tests/make_fixture.py"), str(fx)], check=True, capture_output=True)
    out = ROOT / "libraries" / f"brook_library_{HOST}.json"      # where a real scan lands, so its pictures are found too
    args = [sys.executable, str(ROOT / "scanner/brook_scan.py"), "--host", HOST, "--state", str(tmp), "--out", str(out), "--fl-db", str(fx / "Plugin database")]
    for d in ("VST3", "VSTPlugins", "VSTPlugins32", "CLAP", "lv2"):
        args += ["--only", str(fx / d)]
    subprocess.run(args, check=True, capture_output=True)
    bad = tmp / "not-a-library.json"
    bad.write_text(json.dumps({"hello": "world"}))
    return out, bad, len(json.loads(out.read_text())["plugins"])

def lead(p):
    return p.locator("#lead").inner_text()

shots = "--shots" in sys.argv
if shots:
    SHOTS.mkdir(parents=True, exist_ok=True)
scan, bad, n_scan = fixture_scan()
demo_n = len(json.loads((ROOT / "demo" / "demo_library.json").read_text())["plugins"])

with sync_playwright() as pw:
    b = pw.chromium.launch()
    ctx = b.new_context(viewport={"width": 1600, "height": 940}, device_scale_factor=2 if shots else 1, color_scheme="dark")
    p = ctx.new_page()
    p.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: requests.append(r.url) if not r.url.startswith(("file:", "data:", "blob:")) else None)

    p.goto(PAGE)
    check("first run shows the welcome screen", p.locator(".welcome").is_visible())
    check("first run follows the system's dark setting", p.evaluate("document.documentElement.dataset.theme") == "backroom")
    if shots:
        p.screenshot(path=str(SHOTS / "welcome.png"))

    p.click("[data-try-demo]"); p.wait_for_load_state()
    check("the demo loads", lead(p) == f"{demo_n} of {demo_n}", lead(p))
    check("the data chip says it's the demo", p.locator("#dataBtn").inner_text() == "Demo Library")
    pics = p.locator(".tile img").count()
    check("demo tiles show their pictures", pics > 0, f"{pics} pictures")

    p.click('[data-pick="kind"][data-v="instrument"]')
    inst = int(lead(p).split(" of ")[0])
    check("a filter narrows the shelf", 0 < inst < demo_n, lead(p))
    p.click('[data-addbar]')
    check("a second filter bar can be added", p.locator(".rail").count() == 2)
    p.click('[data-mode="list"]')
    check("List mode shows rows", p.locator(".lrow").count() == inst)
    p.click('[data-sort="maker"]')
    first = p.locator(".lrow .dm").first.inner_text()
    check("a column header sorts", first == sorted(p.locator(".lrow .dm").all_inner_texts(), key=str.lower)[0], first)
    p.fill('[data-f="name"]', "glass*")
    check("a column's find box filters", all(t.lower().startswith("glass") for t in p.locator(".lrow .nm span:last-child").all_inner_texts()))
    p.fill('[data-f="name"]', "")
    p.click('[data-mode="compare"]')
    check("Compare DAWs shows one column per DAW", p.locator(".thead [data-pick='works']").count() == 9)
    p.click('[data-mode="shelf"]')
    p.locator(".tile").first.click()
    check("a tile opens the details panel", p.locator("#drawer").is_visible())
    if shots:
        p.wait_for_timeout(400)
        p.screenshot(path=str(SHOTS / "shelf-dark.png"))
    p.keyboard.press("Escape")
    check("Escape closes the details panel", not p.locator("#drawer").is_visible())

    p.click("#themeBtn"); p.click('[data-theme-pick="paper"]'); p.keyboard.press("Escape")
    check("the light theme applies", p.evaluate("getComputedStyle(document.body).backgroundColor") != "rgb(0, 0, 0)" and
          p.evaluate("document.documentElement.dataset.theme") == "paper")
    p.click('[data-mode="list"]')
    if shots:
        p.wait_for_timeout(400)        # let the mode slider finish moving
        p.screenshot(path=str(SHOTS / "list-light.png"))
    p.click("#themeBtn"); p.click('[data-theme-pick="backroom"]'); p.keyboard.press("Escape")
    p.click('[data-mode="shelf"]')

    p.click("#dataBtn"); p.click("[data-drop-host]"); p.wait_for_load_state()
    check("closing the demo goes back to the welcome screen", p.locator(".welcome").is_visible())

    p.set_input_files("#libFile", str(bad)); p.wait_for_timeout(300)
    check("a file that isn't a library is refused, with the reason", p.locator("#toast").is_visible() and "Nothing added" in p.locator("#toast").inner_text(),
          p.locator("#toast").inner_text() if p.locator("#toast").count() else "")
    p.set_input_files("#libFile", str(scan)); p.wait_for_load_state(); p.wait_for_timeout(300)
    check("a real scan can be added", lead(p) == f"{n_scan} of {n_scan}", lead(p))
    check("it says what was added", "Added 1 library" in p.locator("#toast").inner_text())
    shown = p.evaluate("[...document.querySelectorAll('.tile img')].filter(i => i.complete && i.naturalWidth > 0).length")
    check("the scan's pictures show (from libraries/thumbs_<computer>/)", shown > 0, f"{shown} pictures")
    p.click("#dataBtn")
    check("the data box lists the folders checked", p.locator(".scanbox li").count() >= 5)
    p.keyboard.press("Escape")
    p.reload()
    check("the library is still there after a reload", lead(p) == f"{n_scan} of {n_scan}", lead(p))

    ph = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2 if shots else 1, color_scheme="light").new_page()
    ph.on("pageerror", lambda e: errors.append(str(e)))
    ph.goto(PAGE)
    check("phone, light system: first run follows it", ph.evaluate("document.documentElement.dataset.theme") == "paper")
    ph.click("[data-try-demo]"); ph.wait_for_load_state()
    w = ph.evaluate("[document.documentElement.scrollWidth, innerWidth]")
    check("phone: no sideways page scroll", w[0] <= w[1], str(w))
    if shots:
        ph.wait_for_timeout(400)
        ph.screenshot(path=str(SHOTS / "phone-light.png"))
    b.close()

import shutil
(ROOT / "libraries" / f"brook_library_{HOST}.json").unlink(missing_ok=True)
(ROOT / "libraries" / f"scan_report_{HOST}.txt").unlink(missing_ok=True)
shutil.rmtree(ROOT / "libraries" / f"thumbs_{HOST}", ignore_errors=True)
check("no console or page errors", not errors, "; ".join(errors[:3]))
check("no network requests", not requests, "; ".join(requests[:3]))
print("\nAll app checks passed" if not fails else f"\n{len(fails)} app check(s) failed")
sys.exit(1 if fails else 0)
