#!/usr/bin/env python3
"""Made-up libraries for the demo and for stress tests:

    python tests/make_demo.py                       ->  demo/demo_library.json  (about 140 plugins, two machines)
    python tests/make_demo.py --count 3000 OUT.json ->  a big one, to find what only breaks at scale

Every maker and plugin name here is invented, and every picture is drawn from shapes, so the demo can be
shipped and shown anywhere. The same seed always gives the same library. Stdlib only.
"""
import argparse, base64, json, random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

MAKERS = ["Larkspur Audio", "Fernhill DSP", "Quiet Engine", "Orrery Sound", "Tidewater Labs", "Bramble Instruments",
          "Northlight Audio", "Copperwire", "Saltmarsh Sound", "Kestrel Works", "Halcyon Circuits", "Moth & Lamp",
          "Grainfield", "Velvet Static", "Lowland Audio", "Paper Moon DSP", "Juniper Signal", "Ashgrove Audio"]
STEMS = ["Glass", "Ember", "Tide", "Cinder", "Oxbow", "Moss", "Iron", "Silk", "Drift", "Hollow", "Lumen", "Brass",
         "Quill", "Rook", "Wren", "Flint", "Amber", "Slate", "Kiln", "Marrow", "Pylon", "Thistle", "Gossamer", "Rivet",
         "Cobalt", "Fathom", "Lichen", "Orbit", "Sable", "Tallow", "Umber", "Vesper"]
# job word the plugin's own data uses -> (kind, name endings, VST3 sub-category)
JOBS = {
    "synth":      ("instrument", ["Synth", "Wave", "Pulse", "Osc", "Poly"], "Instrument|Synth"),
    "sampler":    ("instrument", ["Sampler", "Keys", "Strings", "Choir"], "Instrument|Sampler"),
    "drum":       ("instrument", ["Drums", "Kit", "Beat", "Perc"], "Instrument|Drum"),
    "eq":         ("effect", ["EQ", "Tone", "Shelf"], "Fx|EQ"),
    "filter":     ("effect", ["Filter", "Sweep"], "Fx|Filter"),
    "dynamics":   ("effect", ["Comp", "Limit", "Gate", "Glue"], "Fx|Dynamics"),
    "distortion": ("effect", ["Drive", "Fuzz", "Crush", "Heat"], "Fx|Distortion"),
    "reverb":     ("effect", ["Verb", "Hall", "Room", "Space"], "Fx|Reverb"),
    "delay":      ("effect", ["Echo", "Tape", "Delay"], "Fx|Delay"),
    "modulation": ("effect", ["Chorus", "Phase", "Flange", "Wobble"], "Fx|Modulation"),
    "pitch shift": ("effect", ["Tune", "Shift", "Voice"], "Fx|Pitch Shift"),
    "tools":      ("effect", ["Util", "Gain", "Width"], "Fx|Tools"),
    "analyzer":   ("effect", ["Meter", "Scope", "Spectrum"], "Fx|Analyzer"),
}
WEIGHTS = {"synth": 9, "sampler": 4, "drum": 3, "eq": 5, "filter": 3, "dynamics": 7, "distortion": 5, "reverb": 6,
           "delay": 5, "modulation": 4, "pitch shift": 2, "tools": 4, "analyzer": 3}
MACHINES = [("studio-pc", "Windows"), ("laptop", "Darwin")]
ROOTS = {"Windows": [("C:\\Program Files\\Common Files\\VST3", "VST3 standard", True), ("C:\\Program Files\\Common Files\\CLAP", "CLAP standard", True),
                     ("C:\\Program Files\\VSTPlugins", "VST2 common", True), ("C:\\Program Files (x86)\\VSTPlugins", "VST2 common (32-bit)", False)],
         "Darwin": [("/Library/Audio/Plug-Ins/VST3", "VST3 standard", True), ("/Library/Audio/Plug-Ins/Components", "Audio Units", True),
                    ("/Library/Audio/Plug-Ins/CLAP", "CLAP standard", False), ("~/Library/Audio/Plug-Ins/VST3", "VST3 per-user", False)]}


def faceplate(rng, name, kind, job):
    """A plugin 'screenshot' drawn from shapes: a panel, a display and some knobs. SVG as a data URI."""
    hue, dark = rng.randrange(360), rng.random() < 0.7
    bg = f"hsl({hue} {rng.randrange(8, 40)}% {rng.randrange(10, 22) if dark else rng.randrange(72, 88)}%)"
    ink = "hsl(0 0% 92%)" if dark else "hsl(0 0% 12%)"
    hi = f"hsl({(hue + rng.choice([30, 150, 180, 200])) % 360} {rng.randrange(55, 85)}% {rng.randrange(55, 68)}%)"
    w, h = 320, 200
    parts = [f'<rect width="{w}" height="{h}" fill="{bg}"/>',
             f'<rect x="0" y="0" width="{w}" height="26" fill="{ink}" opacity=".08"/>',
             f'<text x="12" y="18" font-family="sans-serif" font-weight="700" font-size="13" fill="{ink}">{name.upper()}</text>']
    dx, dy, dw, dh = 14, 36, rng.choice([150, 190, 292]), rng.choice([64, 84])
    parts.append(f'<rect x="{dx}" y="{dy}" width="{dw}" height="{dh}" rx="4" fill="#000" opacity=".45"/>')
    if kind == "instrument" or job in ("filter", "eq", "analyzer"):
        pts, ph, amp = [], rng.random() * 6, rng.uniform(.25, .42) * dh
        for i in range(0, dw - 8, 4):
            pts.append(f"{dx + 4 + i},{dy + dh / 2 - amp * __import__('math').sin(ph + i / rng.uniform(9, 22)):.1f}")
        parts.append(f'<polyline points="{" ".join(pts)}" fill="none" stroke="{hi}" stroke-width="2"/>')
    else:
        for i in range(rng.randrange(8, 18)):
            bh = rng.uniform(.15, .9) * (dh - 10)
            parts.append(f'<rect x="{dx + 6 + i * 9}" y="{dy + dh - 5 - bh:.1f}" width="6" height="{bh:.1f}" fill="{hi}" opacity=".85"/>')
    knobs = rng.randrange(3, 7)
    space = (w - 28) / knobs
    for i in range(knobs):
        cx, cy, r = 14 + space * (i + .5), dy + dh + 44, min(20, space / 2.6)
        a = rng.uniform(-2.4, 2.4)
        import math
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy}" r="{r:.1f}" fill="{ink}" opacity=".14"/><circle cx="{cx:.1f}" cy="{cy}" r="{r - 4:.1f}" fill="none" stroke="{ink}" stroke-opacity=".5" stroke-width="1.5"/>'
                     f'<line x1="{cx:.1f}" y1="{cy}" x2="{cx + math.sin(a) * (r - 5):.1f}" y2="{cy - math.cos(a) * (r - 5):.1f}" stroke="{hi}" stroke-width="2.5" stroke-linecap="round"/>')
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">{"".join(parts)}</svg>'
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def make(count, seed=7, pictures=True):
    rng = random.Random(seed)
    jobs = [j for j, n in WEIGHTS.items() for _ in range(n)]
    plugins, used = [], set()
    while len(plugins) < count:
        job = rng.choice(jobs)
        kind, ends, sub = JOBS[job]
        name = f"{rng.choice(STEMS)} {rng.choice(ends)}"
        if len(plugins) >= len(STEMS) * 4:                 # big libraries need more names than the word lists give
            name += f" {rng.randrange(2, 99)}"
        pid = name.lower()
        if pid in used:
            continue
        used.add(pid)
        maker = rng.choice(MAKERS)
        version = f"{rng.randrange(1, 4)}.{rng.randrange(0, 10)}.{rng.randrange(0, 20)}"
        year = rng.choice([2019, 2020, 2021, 2022, 2023, 2024, 2025, 2025, 2026, 2026])
        mtime = f"{year}-{rng.randrange(1, 13):02d}-{rng.randrange(1, 29):02d}"
        hosts = [MACHINES[0]] if rng.random() < .55 else [MACHINES[1]] if rng.random() < .35 else MACHINES
        locs, formats = [], set()
        for host, os_ in hosts:
            fmts = ["VST3"] + (["CLAP"] if rng.random() < .3 else []) + (["VST2"] if rng.random() < .35 and os_ == "Windows" else []) + \
                   (["AU"] if os_ == "Darwin" and rng.random() < .8 else [])
            for f in fmts:
                bits = 32 if f == "VST2" and rng.random() < .15 else 64
                if os_ == "Windows":
                    path = {"VST3": f"C:\\Program Files\\Common Files\\VST3\\{maker}\\{name}.vst3", "CLAP": f"C:\\Program Files\\Common Files\\CLAP\\{name}.clap",
                            "VST2": f"C:\\Program Files\\VSTPlugins\\{maker}\\{name.replace(' ', '')}{'_x64' if bits == 64 else ''}.dll"}[f]
                else:
                    path = {"VST3": f"/Library/Audio/Plug-Ins/VST3/{name}.vst3", "AU": f"/Library/Audio/Plug-Ins/Components/{name}.component",
                            "CLAP": f"/Library/Audio/Plug-Ins/CLAP/{name}.clap"}[f]
                locs.append({"host": host, "format": f, "path": path, "bitness": bits, "size": rng.randrange(2, 90) * 1048576 // 10,
                             "mtime": mtime, "version": version})
                formats.add(f)
        plugins.append({
            "id": pid, "name": name, "vendor": maker, "kind": kind, "formats": sorted(formats),
            "bitness": sorted({l["bitness"] for l in locs}), "version": version,
            "sources": {"vendor": "vst3-moduleinfo", "kind": "vst3-moduleinfo", "version": "vst3-moduleinfo"},
            "categories": [{"value": sub, "from": "vst3-moduleinfo"}],
            "tags": [{"tag": job, "trust": "exact", "from": "vst3-moduleinfo"}],
            "fl": {"in_database": False, "favourite": False, "folder": None},
            "locations": locs, "usage": None,
            "thumb": faceplate(rng, name, kind, job) if pictures and rng.random() < .8 else None,
        })
    scans = []
    for host, os_ in MACHINES:
        mine = [p for p in plugins if any(l["host"] == host for l in p["locations"])]
        roots = [{"path": path, "why": why, "exists": ok,
                  "found": sum(1 for p in mine for l in p["locations"] if l["host"] == host and ok and l["path"].startswith(path))}
                 for path, why, ok in ROOTS[os_]]
        scans.append({"host": host, "os": os_, "mode": "quick", "scanner": "demo", "started": "2026-11-28T20:14:02",
                      "finished": "2026-11-28T20:14:31", "roots": roots, "fl_database": None,
                      "files": sum(len([l for l in p["locations"] if l["host"] == host]) for p in mine), "plugins": len(mine)})
    return {"app": "brook", "schema": 1, "demo": True, "scans": scans, "plugins": plugins}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("out", nargs="?", default=str(ROOT / "demo" / "demo_library.json"))
    ap.add_argument("--count", type=int, default=140)
    ap.add_argument("--no-pictures", action="store_true")
    a = ap.parse_args()
    lib = make(a.count, pictures=not a.no_pictures)
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(lib, separators=(",", ":")), "utf-8")
    print(f"{out}: {len(lib['plugins'])} made-up plugins, {sum(1 for p in lib['plugins'] if p['thumb'])} with pictures, {out.stat().st_size // 1024} KB")
