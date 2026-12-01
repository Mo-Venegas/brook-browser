#!/usr/bin/env python3
"""Brook scanner: finds audio plugins and writes brook_library.json.

Standard library only, so it runs on any Windows or Linux Python 3.8+ with
nothing to install. It only READS files and metadata. It never loads plugin code.

  python brook_scan.py --survey          look and count, write nothing
  python brook_scan.py                   quick scan, write the library file
  python brook_scan.py --add D:\\Plugins  remember an extra folder, then scan

See ../CLAUDE.md for what is and isn't verified.
"""
import argparse
import glob
import json
import mmap
import os
import platform
import re
import shutil
import socket
import struct
import sys
import time
from pathlib import Path

SCHEMA = 1
SCANNER_VERSION = "0.4"
HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
IS_MAC = sys.platform == "darwin"

SKIP_DIRS = {"windows", "winsxs", "$recycle.bin", "system volume information",
             "node_modules", ".git", "__pycache__"}
MAX_DEPTH = 8            # below a scan root
SNIFF_LIMIT = 400 << 20  # don't string-search binaries bigger than this

# ---------------------------------------------------------------- binaries --

def pe_info(path):
    """Bitness, export names and version strings of a Windows PE file.

    Reads the headers, the export table and the resource section. Returns None
    if the file isn't a PE image.
    """
    try:
        with open(path, "rb") as f:
            head = f.read(4096)
            if head[:2] != b"MZ" or len(head) < 0x40:
                return None
            (pe,) = struct.unpack_from("<I", head, 0x3C)
            if pe + 4096 > len(head):
                f.seek(0)
                head = f.read(pe + 4096)
            if head[pe:pe + 4] != b"PE\0\0":
                return None
            machine, nsec, _, _, _, opt_size, _ = struct.unpack_from("<HHIIIHH", head, pe + 4)
            opt = pe + 24
            (magic,) = struct.unpack_from("<H", head, opt)
            if magic == 0x20B:
                dd = opt + 112
            elif magic == 0x10B:
                dd = opt + 96
            else:
                return None
            bits = {0x8664: 64, 0xAA64: 64, 0x14C: 32, 0x1C4: 32}.get(machine, 64 if magic == 0x20B else 32)
            (ndirs,) = struct.unpack_from("<I", head, dd - 4)
            sec_off = opt + opt_size
            if sec_off + 40 * nsec > len(head):
                f.seek(0)
                head = f.read(sec_off + 40 * nsec)
            dirs = [struct.unpack_from("<II", head, dd + 8 * i) for i in range(min(ndirs, 16))]
            secs = []
            for i in range(nsec):
                _, vsize, va, rsize, rptr = struct.unpack_from("<8sIIII", head, sec_off + 40 * i)
                secs.append((va, max(vsize, rsize), rptr, rsize))

            def read_rva(rva, n):
                for va, size, rptr, rsize in secs:
                    if va <= rva < va + size:
                        off = rva - va
                        if off >= rsize:
                            return b""
                        f.seek(rptr + off)
                        return f.read(min(n, rsize - off))
                return b""

            exports = set()
            if len(dirs) > 0 and dirs[0][0]:
                d = read_rva(dirs[0][0], 40)
                if len(d) == 40:
                    nnames, names_rva = struct.unpack_from("<I", d, 24)[0], struct.unpack_from("<I", d, 32)[0]
                    nnames = min(nnames, 20000)
                    tbl = read_rva(names_rva, 4 * nnames)
                    rvas = struct.unpack("<%dI" % (len(tbl) // 4), tbl[:len(tbl) // 4 * 4])
                    if rvas:
                        lo, hi = min(rvas), max(rvas)
                        if hi - lo < (4 << 20):
                            blob = read_rva(lo, hi - lo + 512)
                            for r in rvas:
                                end = blob.find(b"\0", r - lo)
                                if end > 0:
                                    exports.add(blob[r - lo:end].decode("latin-1"))
            version = {}
            if len(dirs) > 2 and dirs[2][0]:
                rs = read_rva(dirs[2][0], min(dirs[2][1] or (16 << 20), 16 << 20))
                for key in ("CompanyName", "ProductName", "FileDescription", "FileVersion", "ProductVersion"):
                    k = key.encode("utf-16-le") + b"\0\0"
                    at = rs.find(k)
                    if at < 6:
                        continue
                    (vlen,) = struct.unpack_from("<H", rs, at - 4)   # value length in UTF-16 units
                    if not vlen:
                        continue
                    p = at + len(k)
                    if rs[p:p + 2] == b"\0\0":                        # padding to a 4-byte boundary
                        p += 2
                    val = rs[p:p + 2 * vlen].decode("utf-16-le", "ignore").split("\0")[0].strip()
                    if val:
                        version[key] = val
            return {"bitness": bits, "exports": exports, "version": version}
    except (OSError, struct.error):
        return None


def elf_bitness(path):
    try:
        with open(path, "rb") as f:
            h = f.read(5)
        if h[:4] == b"\x7fELF":
            return {1: 32, 2: 64}.get(h[4])
    except OSError:
        pass
    return None


# A VST3 plugin's sub-category ("Fx|Reverb") is a plain string literal in its
# binary. Finding it is not as sure as reading moduleinfo.json, so facts from
# here are marked "sniffed", one step below "exact".
_SUBCAT = re.compile(rb"[^A-Za-z0-9|_]?(?<![A-Za-z0-9|_])(Fx|Instrument)((?:\|[A-Z][A-Za-z0-9 \-]{1,22}){0,4})\x00")


def sniff(path, want_vst3=False, want_vst2_symbol=False):
    """Search a binary's bytes without loading it. Returns (subcategory, has_vst2_symbol)."""
    subcat, vst2 = None, False
    try:
        size = os.path.getsize(path)
        if size == 0 or size > SNIFF_LIMIT:
            return None, False
        with open(path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
            if want_vst2_symbol:
                vst2 = m.find(b"VSTPluginMain") >= 0
            if want_vst3:
                found = {}
                for needle in (b"Fx", b"Instrument"):
                    at = m.find(needle)
                    while at >= 0 and len(found) <= 12:
                        mt = _SUBCAT.match(m, max(at - 1, 0)) if at else _SUBCAT.match(m, 0)
                        mt = mt or _SUBCAT.match(m, at)
                        if mt and mt.start(1) == at:
                            s = (mt.group(1) + mt.group(2)).decode("ascii")
                            found[s] = found.get(s, 0) + 1
                        at = m.find(needle, at + 2)
                with_sub = [s for s in found if "|" in s]
                heads = {s.split("|")[0] for s in found}
                if len(with_sub) == 1:
                    subcat = with_sub[0]
                elif len(heads) == 1 and found:
                    subcat = heads.pop()          # only the kind is trustworthy
    except (OSError, ValueError):
        pass
    return subcat, vst2


def read_moduleinfo(bundle):
    """VST3 moduleinfo.json (SDK 3.7.5+). It is JSON5-ish: comments and trailing commas."""
    for rel in ("Contents/Resources/moduleinfo.json", "Contents/moduleinfo.json"):
        p = Path(bundle) / rel
        if not p.is_file():
            continue
        try:
            txt = p.read_text("utf-8", "ignore")
            try:
                data = json.loads(txt)
            except ValueError:
                txt = re.sub(r"^\s*//.*$", "", txt, flags=re.M)
                txt = re.sub(r",(\s*[}\]])", r"\1", txt)
                data = json.loads(txt)
        except (OSError, ValueError):
            return None
        out = {"vendor": (data.get("Factory Info") or {}).get("Vendor"), "version": data.get("Version"),
               "name": None, "category": None}
        for c in data.get("Classes") or []:
            if c.get("Category") == "Audio Module Class":
                out["name"] = c.get("Name") or out["name"]
                out["vendor"] = c.get("Vendor") or out["vendor"]
                out["version"] = c.get("Version") or out["version"]
                sub = c.get("Sub Categories")
                if sub:
                    out["category"] = "|".join(sub) if isinstance(sub, list) else str(sub)
                break
        return out
    return None


def read_lv2(bundle):
    name = cls = None
    for ttl in sorted(Path(bundle).glob("*.ttl")):
        try:
            txt = ttl.read_text("utf-8", "ignore")
        except OSError:
            continue
        m = re.search(r'doap:name\s+"([^"]+)"', txt)
        name = name or (m.group(1) if m else None)
        m = re.search(r"\blv2:(\w+)Plugin\b", txt)
        cls = cls or (m.group(1) if m else None)
    return name, cls


# ------------------------------------------------------------------- roots --

def default_roots():
    """(path, why) pairs for a Quick scan on this OS. A starting list, not gospel."""
    roots = []
    if os.name == "nt":
        pf = os.environ.get("ProgramFiles", r"C:\Program Files")
        pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
        local = os.environ.get("LOCALAPPDATA", "")
        for base, tag in ((pf, ""), (pf86, " (32-bit)")):
            roots += [(os.path.join(base, "Common Files", "VST3"), "VST3 standard" + tag),
                      (os.path.join(base, "Common Files", "CLAP"), "CLAP standard" + tag),
                      (os.path.join(base, "Common Files", "VST2"), "VST2 common" + tag),
                      (os.path.join(base, "VSTPlugins"), "VST2 common" + tag),
                      (os.path.join(base, "Steinberg", "VSTPlugins"), "VST2 common" + tag)]
            for p in glob.glob(os.path.join(base, "Image-Line", "FL Studio*", "Plugins", "VST")):
                roots.append((p, "FL Studio's own VST folder" + tag))
        if local:
            roots += [(os.path.join(local, "Programs", "Common", "VST3"), "VST3 per-user"),
                      (os.path.join(local, "Programs", "Common", "CLAP"), "CLAP per-user")]
        try:
            import winreg
            for view, tag in ((winreg.KEY_WOW64_64KEY, ""), (winreg.KEY_WOW64_32KEY, " (32-bit)")):
                try:
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\VST", 0, winreg.KEY_READ | view) as k:
                        roots.append((winreg.QueryValueEx(k, "VSTPluginsPath")[0], "registry VSTPluginsPath" + tag))
                except OSError:
                    pass
        except ImportError:
            pass
    elif IS_MAC:
        for base, tag in (("/Library/Audio/Plug-Ins", "system"), (str(Path.home() / "Library/Audio/Plug-Ins"), "per-user")):
            for d in ("VST3", "VST", "CLAP", "Components", "LV2"):
                roots.append((os.path.join(base, d), f"{d} {tag}"))
    else:
        home = str(Path.home())
        for d in ("vst3", "clap", "vst", "lv2"):
            roots.append((os.path.join(home, "." + d), d.upper() + " per-user"))
            for lib in ("/usr/lib", "/usr/local/lib", "/usr/lib64", "/usr/lib/x86_64-linux-gnu"):
                roots.append((os.path.join(lib, d), d.upper() + " system"))
    for p in os.environ.get("CLAP_PATH", "").split(os.pathsep):
        if p:
            roots.append((p, "CLAP_PATH"))
    seen, out = set(), []
    for p, why in roots:
        key = os.path.normcase(os.path.normpath(p))
        if p and key not in seen:
            seen.add(key)
            out.append((p, why))
    return out


def find_fl_database():
    home = Path.home()
    for docs in (home / "Documents", home / "OneDrive" / "Documents", home / "OneDrive" / "Documentos"):
        p = docs / "Image-Line" / "FL Studio" / "Presets" / "Plugin database"
        if p.is_dir():
            return p
    return None


# ----------------------------------------------------------------- finding --

def walk_root(root, cache, stats):
    """Yield one 'found' dict per plugin file or bundle under root."""
    root = os.path.abspath(root)
    base_depth = root.rstrip(os.sep).count(os.sep)
    for cur, dirs, files in os.walk(root, onerror=lambda e: None):
        if cur.count(os.sep) - base_depth >= MAX_DEPTH:
            dirs[:] = []
        keep = []
        for d in dirs:
            low = d.lower()
            full = os.path.join(cur, d)
            if low.endswith(".vst3"):
                yield from cached(full, cache, stats, lambda p=full: probe_vst3(p))
            elif low.endswith(".lv2"):
                yield from cached(full, cache, stats, lambda p=full: probe_lv2(p))
            elif low.endswith(".clap"):
                yield from cached(full, cache, stats, lambda p=full: probe_simple(p, "CLAP"))
            elif IS_MAC and low.endswith((".vst", ".component")):
                yield from cached(full, cache, stats, lambda p=full, f="VST2" if low.endswith(".vst") else "AU": probe_simple(p, f))
            elif low not in SKIP_DIRS:
                keep.append(d)
        dirs[:] = keep
        for fn in files:
            low = fn.lower()
            full = os.path.join(cur, fn)
            if low.endswith(".vst3"):
                yield from cached(full, cache, stats, lambda p=full: probe_vst3(p))
            elif low.endswith(".clap"):
                yield from cached(full, cache, stats, lambda p=full: probe_simple(p, "CLAP"))
            elif low.endswith(".dll"):
                stats["dll_seen"] += 1
                yield from cached(full, cache, stats, lambda p=full: probe_vst2_dll(p))
            elif low.endswith(".so"):
                yield from cached(full, cache, stats, lambda p=full: probe_vst2_so(p))


def cached(path, cache, stats, probe):
    """Reuse the last result if the file's size and mtime haven't changed."""
    try:
        st = os.stat(path)
    except OSError:
        return
    key = os.path.normcase(path)
    sig = [st.st_size, int(st.st_mtime)]
    hit = cache["files"].get(key)
    if hit and hit["sig"] == sig:
        stats["cache_hits"] += 1
        res = hit["found"]
    else:
        res = probe()
        if res:
            res.update(size=st.st_size if os.path.isfile(path) else None,
                       mtime=time.strftime("%Y-%m-%d", time.localtime(st.st_mtime)))
        stats["probed"] += 1
    cache["files"][key] = {"sig": sig, "found": res}
    cache["seen"].add(key)
    if res:
        yield dict(res)


def blank(path, fmt):
    return {"format": fmt, "path": path, "name": Path(path).stem if path else "", "vendor": None, "vendor_src": None,
            "version": None, "version_src": None, "bitness": None, "category": None, "category_src": None,
            "kind": None, "kind_src": None}


def apply_binary(found, binary):
    """Fill bitness, and vendor/version from the PE version resource."""
    info = pe_info(binary)
    if info:
        found["bitness"] = info["bitness"]
        v = info["version"]
        if v.get("CompanyName") and not found["vendor"]:
            found["vendor"], found["vendor_src"] = v["CompanyName"], "file-properties"
        ver = v.get("ProductVersion") or v.get("FileVersion")
        if ver and not found["version"]:
            found["version"], found["version_src"] = ver.replace(", ", "."), "file-properties"
    else:
        found["bitness"] = elf_bitness(binary)
    return info


def probe_vst3(path):
    found = blank(path, "VST3")
    binary = path
    if os.path.isdir(path):
        binary = None
        mi = read_moduleinfo(path)
        if mi:
            if mi["name"]:
                found["name"] = mi["name"]
            if mi["vendor"]:
                found["vendor"], found["vendor_src"] = mi["vendor"], "vst3-moduleinfo"
            if mi["version"]:
                found["version"], found["version_src"] = mi["version"], "vst3-moduleinfo"
            if mi["category"]:
                found["category"], found["category_src"] = mi["category"], "vst3-moduleinfo"
        inner = sorted(glob.glob(os.path.join(glob.escape(path), "Contents", "*", "*.vst3")) +
                       glob.glob(os.path.join(glob.escape(path), "Contents", "*", "*.so")),
                       key=lambda p: ("x86_64" not in p, p))
        if inner:
            binary = inner[0]
            found["archs"] = sorted({Path(p).parent.name for p in inner})
        else:                                   # macOS: Contents/MacOS/<name>, no extension
            mac = sorted(glob.glob(os.path.join(glob.escape(path), "Contents", "MacOS", "*")))
            binary = mac[0] if mac else None
            ver = read_plist_version(path)
            if ver and not found["version"]:
                found["version"], found["version_src"] = str(ver), "bundle-info"
    if binary and os.path.isfile(binary):
        apply_binary(found, binary)
        if not found["category"]:
            sub, _ = sniff(binary, want_vst3=True)
            if sub:
                found["category"], found["category_src"] = sub, "vst3-binary-string"
    return found


def probe_vst2_dll(path):
    info = pe_info(path)
    if not info or not ({"VSTPluginMain", "main"} & info["exports"]):
        return None                      # an ordinary DLL, not a plugin
    found = blank(path, "VST2")
    apply_binary(found, path)
    return found


def probe_vst2_so(path):
    _, is_vst2 = sniff(path, want_vst2_symbol=True)
    if not is_vst2:
        return None
    found = blank(path, "VST2")
    found["bitness"] = elf_bitness(path)
    return found


def read_plist_version(bundle):
    """macOS bundles (UNVERIFIED on a real Mac): the version from Contents/Info.plist."""
    try:
        import plistlib
        with open(os.path.join(bundle, "Contents", "Info.plist"), "rb") as f:
            d = plistlib.load(f)
        return d.get("CFBundleShortVersionString") or d.get("CFBundleVersion")
    except Exception:
        return None


def probe_simple(path, fmt):
    found = blank(path, fmt)
    if os.path.isfile(path):
        apply_binary(found, path)
    else:
        ver = read_plist_version(path)
        if ver:
            found["version"], found["version_src"] = str(ver), "bundle-info"
    return found


def probe_lv2(path):
    found = blank(path, "LV2")
    name, cls = read_lv2(path)
    if name:
        found["name"] = name
    if cls:
        found["category"], found["category_src"] = cls, "lv2-manifest"
    return found


# ------------------------------------------------------- FL Studio database --

FL_FORMATS = {"vst": "VST2", "vst3": "VST3", "clap": "CLAP", "fruity": "FL", "au": "AU"}


def parse_nfo(path):
    out = {}
    try:
        for line in Path(path).read_text("utf-8", "ignore").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                out[k.strip().lower()] = v.strip()
    except OSError:
        pass
    return out


def nfo_get(nfo, *needles):
    for needle in needles:
        for k, v in nfo.items():
            if needle in k and v:
                return v
    return None


def find_fl_install():
    """Newest 'FL Studio*' folder under Program Files, or None. Used to resolve %FLPath%."""
    hits = []
    for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", "")):
        if base:
            hits += glob.glob(os.path.join(base, "Image-Line", "FL Studio*"))
    hits = [h for h in hits if os.path.isdir(h)]
    return max(hits, key=os.path.getmtime) if hits else None


def fl_path(raw, fl_install):
    """Tidy a path from a .nfo: resolve %FLPath%, and point at a VST3 bundle, not the binary inside it."""
    if not raw:
        return raw
    if fl_install and raw.lower().startswith("%flpath%"):
        raw = fl_install + raw[len("%flpath%"):]
    m = re.search(r"\.vst3[\\/]contents[\\/]", raw, re.I)
    return raw[:m.start() + 5] if m else raw


def read_fl_database(db):
    """FL's own scan results. Layout assumed (UNVERIFIED on a real machine):
    Installed/<Effects|Generators>/<VST|VST3|Fruity|...>/<Name>.fst + .nfo
    and <Effects|Generators>/<category folder>/<Name>.fst for favourites.
    """
    found, favourites = [], {}
    thumbs = {}            # FL keeps a picture of each plugin's window beside its database entry
    db = Path(db)
    fl_install = find_fl_install()
    for fst in db.rglob("*.fst"):
        parts = fst.relative_to(db).parts
        if len(parts) < 2:
            continue
        installed = parts[0].lower() == "installed"
        side = parts[1] if installed else parts[0]
        kind = {"generators": "instrument", "effects": "effect"}.get(side.lower())
        if not kind:
            continue
        bitmap = parse_nfo(fst.with_suffix(".nfo")).get("bitmap")
        for png in ([fst.parent / bitmap] if bitmap else []) + [fst.with_suffix(".png")]:
            if png.is_file() and png.stat().st_size > 0:
                thumbs.setdefault(namekey(fst.stem), str(png))
                break
        if not installed:
            cat = parts[1] if len(parts) > 2 else None
            favourites[namekey(fst.stem)] = cat
            continue
        fmt_dir = parts[2].lower() if len(parts) > 3 else ""
        nfo = parse_nfo(fst.with_suffix(".nfo"))
        path = fl_path(nfo_get(nfo, "file_filename", "filename"), fl_install)
        fmt = FL_FORMATS.get(fmt_dir)
        if not fmt and path:
            fmt = {".vst3": "VST3", ".clap": "CLAP", ".dll": "VST2"}.get(Path(path).suffix.lower())
        f = blank(path, fmt or "FL")
        f["name"] = nfo_get(nfo, "ps_name") or fst.stem
        f["fl_name"] = fst.stem
        f["kind"], f["kind_src"] = kind, "fl-database"
        vendor = nfo_get(nfo, "vendorname", "vendor")
        if vendor:
            f["vendor"], f["vendor_src"] = vendor, "fl-database"
        elif f["format"] == "FL":
            f["vendor"], f["vendor_src"] = "Image-Line", "fl-database"
        cat = nfo_get(nfo, "file_category", "category")
        if cat:
            f["category"], f["category_src"] = cat, "fl-database"
        bits = nfo_get(nfo, "bitsize")
        if bits and bits.isdigit():
            f["bitness"] = int(bits)
        f["in_fl"] = True
        found.append(f)
    return found, favourites, thumbs


# ---------------------------------------------------------------- grouping --

_ARCH = re.compile(r"(?:[ _\-.]*\(?(?:x64|x86|x86_64|64[ \-]?bit|32[ \-]?bit|win64|win32|vst3|vst2|vst)\)?|[ _\-](?:64|32))$", re.I)


def clean_name(name):
    """'Serum_x64' -> 'Serum'. Strips architecture and format suffixes only."""
    prev = None
    name = name.strip()
    while prev != name:
        prev = name
        stripped = _ARCH.sub("", name).strip(" _-.")
        if stripped:
            name = stripped
    return name


def namekey(name):
    return re.sub(r"[^a-z0-9]+", "", clean_name(name).lower())


def vendorkey(v):
    v = re.sub(r"\b(inc|ltd|llc|gmbh|co|corp|corporation|limited|audio software)\b\.?", "", (v or "").lower())
    return re.sub(r"[^a-z0-9]+", "", v)


SRC_RANK = {"vst3-moduleinfo": 0, "fl-database": 1, "lv2-manifest": 1, "vst3-binary-string": 2, "file-properties": 3, "bundle-info": 3}
TRUST = {"vst3-moduleinfo": "exact", "fl-database": "exact", "lv2-manifest": "exact", "vst3-binary-string": "sniffed"}
NOT_TAGS = {"fx", "instrument", "stereo", "mono", "surround", "onlyrt", "onlyofflineprocess", "nooffineprocess",
            "noofflineprocess", "up-downmix", "ambisonics", "external", "plugin", "effect", "generator", "synth fx"}


def tags_from(category, src):
    out = []
    for tok in re.split(r"[|/]", category or ""):
        t = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", tok).strip().lower()
        if t and t not in NOT_TAGS:
            out.append({"tag": t, "trust": TRUST.get(src, "sniffed"), "from": src})
    return out


def kind_from_category(cat, src):
    head = (cat or "").split("|")[0].lower()
    if src == "lv2-manifest":
        return "instrument" if head == "instrument" else "effect"
    return {"instrument": "instrument", "fx": "effect"}.get(head)


def best(items, field):
    """The value of a field from the most trusted source that has one."""
    cands = [(SRC_RANK.get(i.get(field + "_src"), 9), i[field], i.get(field + "_src")) for i in items if i.get(field)]
    if not cands:
        return None, None
    cands.sort(key=lambda c: c[0])
    return cands[0][1], cands[0][2]


def build_records(found, fl_found, favourites, host, thumbs=None):
    # FL database rows that point at a file we also found on disk: fold them in.
    by_path = {os.path.normcase(f["path"]): f for f in found}
    extra = []
    for fl in fl_found:
        twin = by_path.get(os.path.normcase(fl["path"])) if fl["path"] else None
        if twin:
            twin["in_fl"] = True
            twin.setdefault("fl_extra", []).append(fl)
        else:
            # "%FLPath%..." that couldn't be resolved is not evidence of a missing file
            if fl["path"] and os.path.isabs(fl["path"]) and not os.path.exists(fl["path"]):
                fl["missing"] = True
            extra.append(fl)

    groups = {}
    for f in found + extra:
        groups.setdefault(namekey(f["name"]) or f["name"].lower(), []).append(f)

    # "FabFilter Pro-Q 3.dll" next to a VST3 that calls itself "Pro-Q 3": same plugin.
    for key in list(groups):
        for vk in {vendorkey(i["vendor"]) for i in groups[key] if i.get("vendor")}:
            short = key[len(vk):] if vk and key.startswith(vk) else ""
            if len(short) > 2 and short in groups and key in groups:
                groups[short] += groups.pop(key)

    records = []
    for key, items in sorted(groups.items()):
        # Same name, clearly different makers: keep them apart.
        vendors = {}
        for i in items:
            if i.get("vendor"):
                vendors.setdefault(vendorkey(i["vendor"]), []).append(i)
        buckets = [(None, items)]
        if len(vendors) > 1:
            first = next(iter(vendors))
            buckets = [(vk, vi + ([i for i in items if not i.get("vendor")] if vk == first else []))
                       for vk, vi in vendors.items()]
        for vk, its in buckets:
            facts = its + [x for i in its for x in i.get("fl_extra", [])]
            for i in facts:                      # kind implied by a category
                if not i.get("kind") and i.get("category"):
                    k = kind_from_category(i["category"], i["category_src"])
                    if k:
                        i["kind"], i["kind_src"] = k, i["category_src"]
            name_src = min(its, key=lambda i: ({"VST3": 0, "CLAP": 1, "FL": 2}.get(i["format"], 3), len(i["name"])))
            vendor, vendor_src = best(facts, "vendor")
            kind, kind_src = best(facts, "kind")
            version, version_src = best([i for i in facts if not i.get("missing")], "version")
            cats, tags, seen_tags = [], [], set()
            for i in sorted(facts, key=lambda i: SRC_RANK.get(i.get("category_src"), 9)):
                if i.get("category"):
                    c = {"value": i["category"], "from": i["category_src"]}
                    if c not in cats:
                        cats.append(c)
                    for t in tags_from(i["category"], i["category_src"]):
                        if t["tag"] not in seen_tags:
                            seen_tags.add(t["tag"])
                            tags.append(t)
            fav_key = next((namekey(i.get("fl_name") or i["name"]) for i in facts
                            if namekey(i.get("fl_name") or i["name"]) in favourites), None)
            if fav_key and favourites[fav_key]:
                t = favourites[fav_key].strip().lower()
                if t not in seen_tags and t not in NOT_TAGS:
                    tags.append({"tag": t, "trust": "exact", "from": "fl-category-folder"})
            locations = [{"host": host, "format": i["format"], "path": i["path"], "bitness": i.get("bitness"),
                          "size": i.get("size"), "mtime": i.get("mtime"), "version": i.get("version"),
                          **({"missing": True} if i.get("missing") else {}),
                          **({"archs": i["archs"]} if i.get("archs") else {})}
                         for i in its]
            rid = key + ("~" + vk if vk and len(buckets) > 1 else "")
            picture = next((thumbs[k] for k in [namekey(i.get("fl_name") or i["name"]) for i in facts] + [key]
                            if k in (thumbs or {})), None)
            records.append({
                "id": rid, "name": clean_name(name_src["name"]), "vendor": vendor, "kind": kind or "unknown",
                "formats": sorted({i["format"] for i in its}),
                "bitness": sorted({i["bitness"] for i in its if i.get("bitness")}),
                "version": version,
                "sources": {"vendor": vendor_src, "kind": kind_src, "version": version_src},
                "categories": cats, "tags": tags,
                "fl": {"in_database": any(i.get("in_fl") for i in its), "favourite": False,
                       "folder": favourites.get(fav_key) if fav_key else None},
                "locations": locations, "usage": None, "thumb": picture,
            })
    return records


# -------------------------------------------------------------------- main --

class Tee:
    """Print to the screen and keep a copy for the report file."""
    def __init__(self, stream):
        self.stream, self.lines = stream, []

    def write(self, text):
        self.lines.append(text)
        try:
            self.stream.write(text)
        except UnicodeEncodeError:              # old Windows consoles
            self.stream.write(text.encode("ascii", "replace").decode())

    def flush(self):
        self.stream.flush()


def writable_dir(preferred, name):
    """The package folder if we can write there, else a Brook folder in the user's home."""
    for d in (preferred, Path.home() / "Brook" / name):
        try:
            d.mkdir(parents=True, exist_ok=True)
            probe = d / ".write_test"
            probe.write_text("")
            probe.unlink()
            return d
        except OSError:
            continue
    return Path.cwd()


def load_json(path, default):
    try:
        return json.loads(Path(path).read_text("utf-8"))
    except (OSError, ValueError):
        return default


def main(argv=None):
    ap = argparse.ArgumentParser(description="Brook plugin scanner (reads files only, never loads a plugin).")
    ap.add_argument("--survey", action="store_true", help="look and count only; write nothing")
    ap.add_argument("--add", action="append", default=[], metavar="DIR", help="remember an extra folder for every scan")
    ap.add_argument("--forget", action="append", default=[], metavar="DIR", help="stop scanning a remembered folder")
    ap.add_argument("--only", action="append", default=[], metavar="DIR", help="scan just these folders (testing)")
    ap.add_argument("--fl-db", metavar="DIR", help="FL Studio 'Plugin database' folder, if not found automatically")
    ap.add_argument("--no-fl", action="store_true", help="skip FL Studio's database")
    ap.add_argument("--out", metavar="FILE", help="where to write the library JSON")
    ap.add_argument("--state", metavar="DIR", help="where the cache and remembered folders live")
    ap.add_argument("--host", default=socket.gethostname(), help="machine name to record (default: this one)")
    ap.add_argument("--rows", type=int, default=10, help="how many sample rows to print")
    a = ap.parse_args(argv)

    host = a.host
    state_dir = Path(a.state) if a.state else writable_dir(PROJECT / "cache", "cache")
    state_dir.mkdir(parents=True, exist_ok=True)
    tee = sys.stdout = Tee(sys.stdout)
    cfg_path, cache_path = state_dir / f"scan_config_{host}.json", state_dir / f"scan_cache_{host}.json"
    cfg = load_json(cfg_path, {"custom_roots": []})
    norm = lambda p: os.path.normcase(os.path.abspath(p))
    for p in a.add:
        if norm(p) not in map(norm, cfg["custom_roots"]):
            cfg["custom_roots"].append(os.path.abspath(p))
    cfg["custom_roots"] = [p for p in cfg["custom_roots"] if norm(p) not in map(norm, a.forget)]
    if (a.add or a.forget) and not a.survey:
        cfg_path.write_text(json.dumps(cfg, indent=1), "utf-8")

    roots = [(p, "--only") for p in a.only] or default_roots() + [(p, "custom") for p in cfg["custom_roots"]]
    cache = load_json(cache_path, {})
    if cache.get("scanner") != SCANNER_VERSION:
        cache = {"scanner": SCANNER_VERSION, "files": {}}
    cache["seen"] = set()
    stats = {"dll_seen": 0, "probed": 0, "cache_hits": 0}

    started = time.strftime("%Y-%m-%dT%H:%M:%S")
    t0 = time.time()
    print(f"Brook scanner {SCANNER_VERSION} on {host} ({platform.system()} {platform.release()})")
    print("\nFolders checked:")
    found, root_report = [], []
    for p, why in roots:
        if not os.path.isdir(p):
            print(f"  -      {p}   [{why}]  not there")
            root_report.append({"path": p, "why": why, "exists": False, "found": 0})
            continue
        here = list(walk_root(p, cache, stats))
        found += here
        print(f"  {len(here):5d}  {p}   [{why}]")
        root_report.append({"path": p, "why": why, "exists": True, "found": len(here)})
    # A folder reachable from two roots must not count twice.
    uniq = {}
    for f in found:
        uniq.setdefault(os.path.normcase(f["path"]), f)
    found = list(uniq.values())

    fl_found, favourites, thumbs, fl_db = [], {}, {}, None
    if not a.no_fl:
        fl_db = Path(a.fl_db) if a.fl_db else find_fl_database()
        if fl_db and fl_db.is_dir():
            fl_found, favourites, thumbs = read_fl_database(fl_db)
            print(f"\nFL Studio database: {fl_db}\n  {len(fl_found)} installed entries, {len(favourites)} sorted into FL's category folders, {len(thumbs)} with a picture")
            if True:
                nfos = sorted((fl_db / "Installed").rglob("*.nfo")) if (fl_db / "Installed").is_dir() else []
                sample = max(nfos[:400], key=lambda f: f.stat().st_size, default=None)
                if sample and a.rows:
                    print(f"  One raw .nfo so the field names can be checked ({sample.name}):")
                    for line in sample.read_text("utf-8", "ignore").splitlines()[:25]:
                        print("    | " + line)
        else:
            print("\nFL Studio database: not found" + (f" at {fl_db}" if fl_db else " (looked under Documents\\Image-Line)"))

    records = build_records(found, fl_found, favourites, host, thumbs)

    by = lambda fn: {k: sum(1 for r in records if fn(r) == k) for k in sorted({fn(r) for r in records})}
    fmt_counts = {}
    for r in records:
        for f in r["formats"]:
            fmt_counts[f] = fmt_counts.get(f, 0) + 1
    print(f"\n{len(found)} plugin files on disk -> {len(records)} plugins"
          f"   ({stats['dll_seen']} DLLs looked at, {stats['cache_hits']} from cache, {time.time() - t0:.1f}s)")
    print("  by format: " + (", ".join(f"{k} {v}" for k, v in sorted(fmt_counts.items())) or "none"))
    print("  by kind:   " + (", ".join(f"{k} {v}" for k, v in by(lambda r: r["kind"]).items()) or "none"))
    known = lambda field: sum(1 for r in records if r["sources"][field])
    if records:
        n = len(records)
        print(f"  coverage:  vendor known {known('vendor')}/{n}, kind known {known('kind')}/{n}, "
              f"has a category {sum(1 for r in records if r['categories'])}/{n}, "
              f"in more than one format {sum(1 for r in records if len(r['formats']) > 1)}/{n}")
        spread = {}
        for r in records:
            for t in r["tags"]:
                spread[t["tag"]] = spread.get(t["tag"], 0) + 1
        top = sorted(spread.items(), key=lambda kv: -kv[1])[:15]
        print("  tag spread (a tag on most of the library tells you nothing):")
        print("    " + (", ".join(f"{t} {c} ({100 * c // n}%)" for t, c in top) or "no tags yet"))
        print(f"\nFirst {min(a.rows, n)} rows:")
        for r in records[:a.rows]:
            print(f"  {r['name'][:28]:28} {(r['vendor'] or '?')[:20]:20} {r['kind']:10} "
                  f"{'/'.join(r['formats']):14} {'/'.join(str(b) for b in r['bitness']) or '?':6} "
                  f"{', '.join(t['tag'] for t in r['tags'][:3])}")

    if a.survey:
        print("\nSurvey only: nothing was written.")
        return 0

    out = Path(a.out) if a.out else writable_dir(PROJECT / "libraries", "libraries") / f"brook_library_{host}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    # Copy FL's pictures next to the library so the viewer can show them. Copies only; FL's files are untouched.
    pics_dir, copied = out.parent / f"thumbs_{host}", 0
    for r in records:
        src, r["thumb"] = r.get("thumb"), None
        if src:
            try:
                pics_dir.mkdir(exist_ok=True)
                shutil.copyfile(src, pics_dir / (r["id"] + ".png"))
                r["thumb"] = f"thumbs_{host}/{r['id']}.png"
                copied += 1
            except OSError:
                pass
    print(f"\nPictures: {copied} of {len(records)} plugins have one from FL Studio" + (f" (copied to {pics_dir.name})" if copied else ""))
    library = {"app": "brook", "schema": SCHEMA,
               "scans": [{"host": host, "os": platform.system(), "mode": "quick", "scanner": SCANNER_VERSION,
                          "started": started, "finished": time.strftime("%Y-%m-%dT%H:%M:%S"),
                          "roots": root_report, "fl_database": str(fl_db) if fl_db and fl_found else None,
                          "files": len(found), "plugins": len(records)}],
               "plugins": records}
    out.write_text(json.dumps(library, indent=1), "utf-8")
    cache["files"] = {k: v for k, v in cache["files"].items() if k in cache["seen"]}
    del cache["seen"]
    cache_path.write_text(json.dumps(cache), "utf-8")
    print(f"\nWrote {out}  ({out.stat().st_size // 1024} KB). Import it in the viewer.")
    report = out.with_name(f"scan_report_{host}.txt")
    report.write_text("".join(tee.lines), "utf-8")
    print(f"Report saved as {report.name} beside it (this text; handy if something looks wrong).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
