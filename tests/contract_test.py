#!/usr/bin/env python3
"""The library file's contract: python tests/contract_test.py [--accept]

1. Every library file this project can see (the fixture scan, plus any in libraries/) must match
   schema/library.schema.json. The schema is the promise any other reader (the viewer, a Rust port) relies on.
2. Golden case: the scanner run over the fake plugin tree must give the same plugins, kinds, formats and makers
   as tests/golden/fixture_scan.json. A port of the scanner passes when it gives the same answer.
   --accept rewrites the golden file; use it only for a change that was meant.

Stdlib only: a small validator for the parts of JSON Schema the schema uses.
"""
import json, re, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = json.loads((ROOT / "schema" / "library.schema.json").read_text("utf-8"))
GOLDEN = ROOT / "tests" / "golden" / "fixture_scan.json"
TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}

def is_type(v, t):
    if t == "integer": return isinstance(v, int) and not isinstance(v, bool)
    if t == "number": return isinstance(v, (int, float)) and not isinstance(v, bool)
    return isinstance(v, TYPES[t])

def validate(v, s, at="$"):
    errs = []
    if "type" in s:
        ts = s["type"] if isinstance(s["type"], list) else [s["type"]]
        if not any(is_type(v, t) for t in ts): return [f"{at}: expected {' or '.join(ts)}, got {type(v).__name__}"]
    if "enum" in s and v not in s["enum"]: errs.append(f"{at}: {v!r} not one of {s['enum']}")
    if isinstance(v, str):
        if len(v) < s.get("minLength", 0): errs.append(f"{at}: too short")
        if "pattern" in s and not re.search(s["pattern"], v): errs.append(f"{at}: {v!r} doesn't match {s['pattern']}")
    if is_type(v, "integer") and "minimum" in s and v < s["minimum"]: errs.append(f"{at}: below {s['minimum']}")
    if isinstance(v, dict):
        errs += [f"{at}: missing {k}" for k in s.get("required", []) if k not in v]
        for k, sub in s.get("properties", {}).items():
            if k in v: errs += validate(v[k], sub, f"{at}.{k}")
    if isinstance(v, list):
        if len(v) < s.get("minItems", 0): errs.append(f"{at}: needs at least {s['minItems']} item(s)")
        if "items" in s:
            for i, x in enumerate(v): errs += validate(x, s["items"], f"{at}[{i}]")
    return errs

def scan_fixture():
    tmp = Path(tempfile.mkdtemp()); fx = tmp / "fx"
    subprocess.run([sys.executable, str(ROOT / "tests/make_fixture.py"), str(fx)], check=True, capture_output=True)
    out = tmp / "lib.json"
    args = [sys.executable, str(ROOT / "scanner/brook_scan.py"), "--host", "fixture", "--state", str(tmp), "--out", str(out), "--fl-db", str(fx / "Plugin database")]
    for d in ("VST3", "VSTPlugins", "VSTPlugins32", "CLAP", "lv2"):
        args += ["--only", str(fx / d)]
    subprocess.run(args, check=True, capture_output=True)
    return json.loads(out.read_text("utf-8"))

def essence(lib):
    return sorted([p["id"], p["kind"], p["formats"], p["vendor"], sorted(t["tag"] for t in p["tags"])] for p in lib["plugins"])

fails = 0
def check(name, ok, detail=""):
    global fails
    print(("  ok   " if ok else "  FAIL ") + name + (f"\n         {detail}" if detail and not ok else ""))
    fails += not ok

lib = scan_fixture()
errs = validate(lib, SCHEMA)
check(f"fixture scan matches the schema ({len(lib['plugins'])} plugins)", not errs, "\n         ".join(errs[:10]))
for f in sorted((ROOT / "libraries").glob("brook_library_*.json")) + sorted((ROOT / "demo").glob("*.json")):
    errs = validate(json.loads(f.read_text("utf-8")), SCHEMA)
    check(f"{f.parent.name}/{f.name} matches the schema", not errs, "\n         ".join(errs[:10]))
got = essence(lib)
if "--accept" in sys.argv or not GOLDEN.exists():
    GOLDEN.write_text(json.dumps(got, indent=1) + "\n", "utf-8")
    print(f"  wrote {GOLDEN.relative_to(ROOT)} ({len(got)} plugins)")
else:
    want = json.loads(GOLDEN.read_text("utf-8"))
    diff = [f"- {w}" for w in want if w not in got] + [f"+ {g}" for g in got if g not in want]
    check(f"fixture scan gives the golden answer ({len(want)} plugins)", not diff, "\n         ".join(diff[:12]))
print("\nAll contract checks passed" if not fails else f"\n{fails} contract check(s) failed")
sys.exit(1 if fails else 0)
