#!/usr/bin/env python3
"""Builds a fake plugin tree to test the scanner where no real plugins exist.

  python make_fixture.py <dir>

Makes tiny but structurally valid PE files (with an export table and a version
resource string), VST3 bundles with and without moduleinfo.json, a CLAP, an LV2
bundle, decoy DLLs, and an FL Studio 'Plugin database' laid out the way the
scanner ASSUMES FL lays it out. Passing here proves the code paths, not that
the assumptions match a real machine.
"""
import json
import struct
import sys
from pathlib import Path


def pe(exports=(), bits=64, company=None, version=None, strings=()):
    """A minimal PE image: one .edata section, one .rsrc section."""
    names = [e.encode() + b"\0" for e in exports]
    ed_rva, rs_rva = 0x1000, 0x2000
    table_off = 40
    str_off = table_off + 4 * len(names)
    edata = bytearray(40)
    struct.pack_into("<I", edata, 24, len(names))
    struct.pack_into("<I", edata, 32, ed_rva + table_off)
    ptrs, blob, off = b"", b"", str_off
    for n in names:
        ptrs += struct.pack("<I", ed_rva + off)
        blob += n
        off += len(n)
    edata += ptrs + blob + b"".join(s.encode() + b"\0" for s in strings)
    edata += b"\0" * (-len(edata) % 0x200)

    def vs_string(key, val):
        k = key.encode("utf-16-le") + b"\0\0"
        head_len = 6 + len(k)
        pad = b"\0" * (-head_len % 4)
        v = val.encode("utf-16-le") + b"\0\0"
        return struct.pack("<HHH", head_len + len(pad) + len(v), len(val) + 1, 1) + k + pad + v

    rsrc = b"\0" * 16
    if company:
        rsrc += vs_string("CompanyName", company)
        rsrc += b"\0" * (-len(rsrc) % 4)
    if version:
        rsrc += vs_string("ProductVersion", version)
    rsrc += b"\0" * (-len(rsrc) % 0x200)

    opt_size = 240 if bits == 64 else 224
    dos = bytearray(0x40)
    dos[:2] = b"MZ"
    struct.pack_into("<I", dos, 0x3C, 0x40)
    coff = struct.pack("<HHIIIHH", 0x8664 if bits == 64 else 0x14C, 2, 0, 0, 0, opt_size, 0x2022)
    opt = bytearray(opt_size)
    struct.pack_into("<H", opt, 0, 0x20B if bits == 64 else 0x10B)
    dd = 112 if bits == 64 else 96
    struct.pack_into("<I", opt, dd - 4, 16)
    struct.pack_into("<II", opt, dd, ed_rva, len(edata))
    struct.pack_into("<II", opt, dd + 16, rs_rva, len(rsrc))
    raw0 = 0x400
    secs = struct.pack("<8sIIIIIIHHI", b".edata", len(edata), ed_rva, len(edata), raw0, 0, 0, 0, 0, 0x40000040)
    secs += struct.pack("<8sIIIIIIHHI", b".rsrc", len(rsrc), rs_rva, len(rsrc), raw0 + len(edata), 0, 0, 0, 0, 0x40000040)
    head = bytes(dos) + b"PE\0\0" + coff + bytes(opt) + secs
    return head + b"\0" * (raw0 - len(head)) + bytes(edata) + rsrc


def png(w=8, h=6, rgb=(200, 120, 90)):
    """A tiny valid PNG, standing in for FL's plugin thumbnails."""
    import zlib
    raw = b"".join(b"\0" + bytes(rgb) * w for _ in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data) if isinstance(data, bytes) else path.write_text(data, "utf-8")


# name, vendor, vst3 sub-category, how the VST3 is packaged, other formats
PLUGINS = [
    ("Pro-Q 3", "FabFilter", "Fx|EQ", "bundle+info", ["vst2", "clap"]),
    ("Pro-R 2", "FabFilter", "Fx|Reverb", "bundle+info", ["vst2"]),
    ("Pro-C 2", "FabFilter", "Fx|Dynamics", "bundle+info", ["vst2-prefixed"]),
    ("Serum", "Xfer Records", "Instrument|Synth", "file", ["vst2"]),
    ("OTT", "Xfer Records", None, None, ["vst2", "vst2-32"]),
    ("Vital", "Vital Audio", "Instrument|Synth", "bundle+info", ["clap"]),
    ("Valhalla Supermassive", "Valhalla DSP, LLC", "Fx|Reverb", "file", ["vst2"]),
    ("ValhallaRoom", "Valhalla DSP, LLC", "Fx|Reverb", "file", []),
    ("Decapitator", "Soundtoys", "Fx|Distortion", "bundle", []),
    ("EchoBoy", "Soundtoys", "Fx|Delay", "bundle", []),
    ("Kontakt 7", "Native Instruments", "Instrument|Sampler", "bundle+info", []),
    ("Massive", "Native Instruments", None, None, ["vst2"]),
    ("Diva", "u-he", "Instrument|Synth", "bundle+info", ["clap", "vst2"]),
    ("Surge XT", "Surge Synth Team", "Instrument|Synth", "bundle+info", ["clap"]),
    ("TAL-NoiseMaker", "TAL", None, None, ["vst2", "vst2-32"]),
    ("TAL-Chorus-LX", "TAL", "Fx|Modulation", "file", []),
    ("Ozone 11 Maximizer", "iZotope", "Fx|Mastering|Dynamics", "bundle+info", []),
    ("Neutron 4 Compressor", "iZotope", "Fx|Dynamics", "bundle+info", []),
    ("RX 10 De-click", "iZotope", "Fx|Restoration", "bundle+info", []),
    ("SPAN", "Voxengo", "Fx|Analyzer", "file", ["vst2"]),
    ("LABS", "Spitfire Audio", "Instrument|Sampler", "file", []),
    ("Sitala", "Decomposer", "Instrument|Drum", "file", []),
    ("Synth1", None, None, None, ["vst2-32"]),
    ("Dexed", "Digital Suburban", "Instrument|Synth", "file", ["vst2"]),
    ("Kilohearts Snap Heap", "Kilohearts", "Fx", "file", []),
    ("ZebraHZ", "u-he", "Instrument|Synth", "bundle+info", []),
    ("Compressor", "Acme Audio", "Fx|Dynamics", "bundle+info", []),
    ("Compressor", "Other Maker", None, None, ["vst2"]),
    ("MeldaProduction MAutoPitch", None, None, None, ["vst2"]),
    ("Camel Crusher", None, None, None, ["vst2-32"]),
]
FL_NATIVE = [("Sytrus", "Generators", "Synth classic"), ("Harmor", "Generators", "Synth special"),
             ("FLEX", "Generators", "Synth classic"), ("3x Osc", "Generators", None),
             ("Fruity Parametric EQ 2", "Effects", "Filter"), ("Fruity Limiter", "Effects", "Dynamics"),
             ("Fruity Reeverb 2", "Effects", "Delay reverb"), ("Gross Beat", "Effects", None),
             ("Maximus", "Effects", "Dynamics"), ("Fruity Delay 3", "Effects", "Delay reverb")]


def build(root):
    root = Path(root)
    vst3, vst2, vst2_32, clap = root / "VST3", root / "VSTPlugins", root / "VSTPlugins32", root / "CLAP"
    db = root / "Plugin database"
    for name, vendor, cat, pack, others in PLUGINS:
        stem = name.replace(" ", "")
        kindly = "Generators" if (cat or "").startswith("Instrument") or name in ("Massive", "Synth1", "TAL-NoiseMaker") else "Effects"
        if pack:
            cat_string = [cat] if cat and pack != "bundle+info" else []
            if name == "Decapitator":
                cat_string += ["Fx|EQ", "Fx|Delay"]          # ambiguous: several literals in one binary
            binary = pe(["GetPluginFactory"], 64, vendor, "1.2.3", cat_string)
            if pack == "file":
                target = vst3 / f"{name}.vst3"
                put(target, binary)
            else:
                target = vst3 / vendor / f"{name}.vst3"
                put(target / "Contents" / "x86_64-win" / f"{name}.vst3", binary)
                if pack == "bundle+info":
                    info = {"Name": name, "Version": "1.2.3", "Factory Info": {"Vendor": vendor},
                            "Classes": [{"Category": "Component Controller Class", "Name": name + " Controller"},
                                        {"Category": "Audio Module Class", "Name": name, "Vendor": vendor,
                                         "Version": "1.2.3", "Sub Categories": cat.split("|")}]}
                    text = json.dumps(info, indent=2)
                    if name == "Diva":                        # JSON5 habits real files have
                        text = "// generated\n" + text.replace('"Version": "1.2.3",\n  "Factory', '"Version": "1.2.3", \n  "Factory').rstrip("}\n") + ",\n}\n"
                    put(target / "Contents" / "Resources" / "moduleinfo.json", text)
            fl_dir = db / "Installed" / kindly / "VST3"
            put(fl_dir / f"{name}.fst", b"\0")
            put(fl_dir / f"{name}.nfo", f"ps_name={name}\nps_files=1\nps_file_filename_0={target}\n"
                                        f"ps_file_vendorname_0={vendor}\nps_file_bitsize_0=64\n")
        for o in others:
            if o == "vst2":
                p = vst2 / (vendor or "misc") / f"{stem}_x64.dll"
                put(p, pe(["VSTPluginMain", "main"], 64, vendor, "1.2.0"))
                if name != "MeldaProduction MAutoPitch":       # one that FL hasn't scanned
                    fl_dir = db / "Installed" / kindly / "VST"
                    put(fl_dir / f"{stem}_x64.fst", b"\0")
                    put(fl_dir / f"{stem}_x64.nfo", f"ps_name={name}\nps_file_filename_0={p}\n"
                                                    + (f"ps_file_vendorname_0={vendor}\n" if vendor else "") + "ps_file_bitsize_0=64\n")
            elif o == "vst2-prefixed":
                put(vst2 / vendor / f"{vendor} {name}.dll", pe(["VSTPluginMain"], 64, vendor, "1.2.0"))
            elif o == "vst2-32":
                put(vst2_32 / f"{stem}.dll", pe(["main"], 32, vendor, "1.0.0"))
            elif o == "clap":
                put(clap / f"{name}.clap", pe(["clap_entry"], 64, vendor, "1.2.3"))
    # decoys: ordinary DLLs that sit in plugin folders
    put(vst2 / "FabFilter" / "libcrypto-3.dll", pe(["EVP_sha256", "mainline"], 64, "OpenSSL"))
    put(vst2 / "misc" / "vcruntime140.dll", pe(["memcpy"], 64, "Microsoft"))
    put(vst2 / "misc" / "readme.dll", b"not a PE file at all")
    put(vst2 / "node_modules" / "Hidden_x64.dll", pe(["VSTPluginMain"], 64))
    # FL natives and favourites folders
    for name, side, cat in FL_NATIVE:
        put(db / "Installed" / side / "Fruity" / f"{name}.fst", b"\0")
        put(db / "Installed" / side / "Fruity" / f"{name}.nfo", f"ps_name={name}\n")
        if cat:
            put(db / side / cat / f"{name}.fst", b"\0")
            put(db / side / cat / f"{name}.nfo", f"Bitmap={name}.png\n")
            put(db / side / cat / f"{name}.png", png())
    put(db / "Effects" / "Dynamics" / "Pro-C 2.fst", b"\0")
    put(db / "Effects" / "Dynamics" / "Pro-C 2.png", png())
    put(db / "Installed" / "Effects" / "VST" / "GoneReverb.fst", b"\0")
    put(db / "Installed" / "Effects" / "VST" / "GoneReverb.nfo",
        f"ps_name=GoneReverb\nps_file_filename_0={vst2 / 'GoneReverb.dll'}\nps_file_vendorname_0=Vanished Audio\n")
    # LV2
    lv2 = root / "lv2" / "calf-reverb.lv2"
    put(lv2 / "manifest.ttl", '@prefix lv2: <http://lv2plug.in/ns/lv2core#> .\n<urn:calf:reverb> a lv2:Plugin, lv2:ReverbPlugin ;\n  doap:name "Calf Reverb" .\n')
    return root


if __name__ == "__main__":
    print(build(sys.argv[1]))
