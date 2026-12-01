#!/usr/bin/env python3
"""Brook's themes, from a few inputs:  python theme/build.py

A theme is three choices (a base tint, an accent, a contrast level), in the way Linear builds theirs.
Every colour the UI uses is worked out from those in OKLCH, checked for contrast, and written three ways:

  theme/out/tokens.css               CSS variables, one block per theme and contrast (the web viewer and lab)
  theme/out/brook.<theme>.tokens.json   Design Tokens (DTCG 2025.10) for design tools and other code
  theme/out/tokens.rs                Rust constants, for the DAW

To add a theme, add a line to THEMES. To change a role everywhere, change it in roles(). Nothing else holds a colour.
"""
import json, math, sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / "out"

# name: (label, base hue, base chroma, accent (L, C, h)).  Base chroma is how tinted the dark surfaces are.
THEMES = {
    "backroom": ("Back Room", 320, 0.008, (0.87, 0.11, 92)),     # near-neutral plum-black, pale yellow: the default
    "graphite": ("Graphite", 260, 0.004, (0.87, 0.11, 92)),      # as neutral as it goes
    "wine":     ("Wine", 5, 0.022, (0.87, 0.11, 92)),            # oxblood black
    "paper":    ("Paper", 85, 0.012, (0.48, 0.110, 80)),         # light: warm off-white, ochre accent (for people who want light)
}
LIGHT = {"paper"}       # themes built with the light lightness map
CONTRASTS = ("normal", "high")

def mix(c1, c2, t):
    """Blend two OKLCH colours in OKLab, t of the way from c1 to c2 (a solid colour, so contrast can be checked)."""
    lab = lambda L, C, h: (L, C * math.cos(math.radians(h)), C * math.sin(math.radians(h)))
    (L1, a1, b1), (L2, a2, b2) = lab(*c1), lab(*c2)
    L, a, b = L1 + (L2 - L1) * t, a1 + (a2 - a1) * t, b1 + (b2 - b1) * t
    return (L, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360)

def roles(base_h, base_c, accent, high, light=False):
    """Every colour role as OKLCH (lightness 0-1, chroma, hue). The second lightness is for high contrast."""
    pick = lambda normal, hi: hi if high else normal
    surface = lambda normal, hi, tint=1.0: (pick(normal, hi), base_c * tint, base_h)
    if light:       # not an inversion: paper-like surfaces, cards brightest, ink dark and warm
        return {
            "surface.band":          surface(.915, .900),
            "surface.page":          surface(.955, .950),
            "surface.panel":         surface(.975, .975),
            "surface.panel-header":  surface(.935, .925),
            "surface.card":          surface(.993, .995, .5),
            "surface.card-hover":    surface(.950, .940),
            "surface.meter":         surface(.925, .915),       # count bars behind filter values: a shade darker than the panel
            "border.subtle":         surface(.870, .800, 1.2),
            "border.control":        surface(.560, .450, 1.5),
            "text.primary":          (pick(.250, .180), .020, 60),
            "text.secondary":        (pick(.430, .330), .015, base_h),
            "text.tertiary":         (pick(.500, .400), .015, base_h),
            "accent.fill":           accent,
            "accent.on":             (.985, .010, accent[2]),
            "accent.tint":           mix(surface(.975, .975), accent, .10),
            "accent.tint-strong":    mix(surface(.975, .975), accent, .14),
            "kind.instrument":       (.560, .100, 165),
            "kind.effect":           (.540, .120, 265),
            "kind.unknown":          (pick(.500, .400), .015, base_h),
            "status.warn":           (.520, .150, 30),
            "media.well":            surface(.900, .880),
            "media.groove":          surface(.860, .830),
        }
    return {
        "surface.band":          surface(.150, .120),        # masthead; the darkest hard-edged zone
        "surface.page":          surface(.185, .150),
        "surface.panel":         surface(.212, .180),
        "surface.panel-header":  surface(.255, .235),
        "surface.card":          surface(.272, .255),
        "surface.card-hover":    surface(.312, .300),
        "surface.meter":         surface(.272, .255),        # count bars behind filter values
        "border.subtle":         surface(.345, .450, 1.2),   # dividers; decoration, so no contrast floor
        "border.control":        surface(.600, .720, 1.5),   # outlines of things you can press; 3:1 floor
        "text.primary":          (pick(.930, .970), .025, 85),   # warm paper white
        "text.secondary":        (pick(.775, .860), .012, base_h),
        "text.tertiary":         (pick(.700, .790), .012, base_h),
        "accent.fill":           accent,                     # selection, current state, the one main action
        "accent.on":             (.22, .04, accent[2]),      # text on an accent fill
        "accent.tint":           mix(surface(.212, .180), accent, .13),   # a tint plus a 1 px accent outline marks what's on
        "accent.tint-strong":    mix(surface(.212, .180), accent, .24),   # the count bar inside an "on" row
        "kind.instrument":       (.82, .07, 165),            # small marks only, never a background
        "kind.effect":           (.78, .075, 265),
        "kind.unknown":          (pick(.700, .790), .012, base_h),
        "status.warn":           (.80, .09, 20),
        "media.well":            surface(.125, .100),        # behind pictures
        "media.groove":          surface(.200, .210),
    }

# Sizes and type. One number, `scale`, multiplies all of them: plugin users' loudest complaint is text that won't grow.
FIXED = {
    "font.family.ui": ("fontFamily", ["Bricolage Grotesque", "ui-sans-serif", "sans-serif"]),
    "font.family.mono": ("fontFamily", ["DM Mono", "ui-monospace", "monospace"]),
    "font.size.xs": ("dimension", 11.5), "font.size.sm": ("dimension", 13), "font.size.md": ("dimension", 15),
    "font.size.lg": ("dimension", 21), "font.size.xl": ("dimension", 24),
    "radius.sm": ("dimension", 3), "radius.md": ("dimension", 6), "radius.pill": ("dimension", 18),
    "space.1": ("dimension", 4), "space.2": ("dimension", 8), "space.3": ("dimension", 12), "space.4": ("dimension", 20),
    "size.control": ("dimension", 36), "size.row": ("dimension", 38), "size.target-min": ("dimension", 24),
    "scale": ("number", 1.0),
}
# short names the web CSS already uses
CSS_ALIAS = {"surface.band": "band", "surface.page": "bg", "surface.panel": "panel", "surface.panel-header": "panel-h", "surface.card": "card",
             "surface.card-hover": "card-hi", "surface.meter": "meter", "border.subtle": "line", "border.control": "ctl", "text.primary": "ink", "text.secondary": "ink2",
             "text.tertiary": "ink3", "accent.fill": "accent", "accent.on": "accent-ink", "accent.tint": "accent-tint", "accent.tint-strong": "accent-tint2", "kind.instrument": "inst", "kind.effect": "fx",
             "kind.unknown": "unk", "status.warn": "warn", "media.well": "vinyl", "media.groove": "groove"}

def oklch_to_rgb(L, C, h):
    a, b = C * math.cos(math.radians(h)), C * math.sin(math.radians(h))
    l, m, s = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3, (L - 0.1055613458 * a - 0.0638541728 * b) ** 3, (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    lin = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
           -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)
    return lin

def to_hex(L, C, h):
    while True:                                   # pull chroma in until the colour exists on a screen
        lin = oklch_to_rgb(L, C, h)
        if all(-0.0005 <= x <= 1.0005 for x in lin) or C < 0.001:
            break
        C *= 0.95
    enc = lambda x: 12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055
    rgb = [max(0, min(255, round(enc(max(0.0, min(1.0, x))) * 255))) for x in lin]
    return "#%02x%02x%02x" % tuple(rgb), rgb, (round(L, 3), round(C, 4), h)

def contrast(a, b):
    lum = lambda rgb: sum(w * ((c / 255) / 12.92 if c / 255 <= 0.03928 else ((c / 255 + 0.055) / 1.055) ** 2.4) for w, c in zip((0.2126, 0.7152, 0.0722), rgb))
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)

SURFACES = ["surface.page", "surface.panel", "surface.panel-header", "surface.card", "surface.card-hover"]
CHECKS = [(t, s, 4.5) for t in ("text.primary", "text.secondary", "text.tertiary") for s in SURFACES] + \
         [("border.control", s, 3.0) for s in SURFACES] + [("accent.on", "accent.fill", 4.5), ("accent.fill", "surface.panel-header", 4.5),
          ("kind.instrument", "surface.card", 3.0),
          ("text.primary", "accent.tint", 4.5), ("text.primary", "surface.meter", 4.5), ("text.secondary", "surface.meter", 4.5), ("accent.fill", "accent.tint", 4.5), ("text.secondary", "accent.tint", 4.5),
          ("accent.fill", "accent.tint-strong", 4.5), ("accent.fill", "surface.panel", 3.0), ("kind.effect", "surface.card", 3.0), ("status.warn", "surface.card", 4.5)]

def nest(flat):
    root = {}
    for key, val in flat.items():
        node = root
        *path, leaf = key.split(".")
        for p in path:
            node = node.setdefault(p, {})
        node[leaf] = val
    return root

def main():
    OUT.mkdir(exist_ok=True)
    css, rs, failed, worst = [], ["// Generated by theme/build.py. Do not edit: change THEMES or roles() and rebuild.", "#![allow(dead_code)]", "pub type Rgb = [u8; 3];", ""], [], 99
    dim = lambda v: f"calc({v}px * var(--scale))"
    css.append(":root{" + "".join(f"--{k.replace('.', '-')}:{', '.join(repr(x) if ' ' in x else x for x in v) if t == 'fontFamily' else (v if t == 'number' else dim(v))};"
                                  for k, (t, v) in FIXED.items()) + "}")
    for name, (label, bh, bc, accent) in THEMES.items():
        for level in CONTRASTS:
            flat = {k: to_hex(*v) for k, v in roles(bh, bc, accent, level == "high", name in LIGHT).items()}
            for fg, bg, floor in CHECKS:
                c = contrast(flat[fg][1], flat[bg][1]); worst = min(worst, c / floor)
                if c < floor:
                    failed.append(f"{name}/{level}: {fg} on {bg} is {c:.2f}:1, needs {floor}")
            sel = f':root[data-theme="{name}"][data-contrast="{level}"]' + (f',:root:not([data-theme])' if name == "backroom" and level == "normal" else "")
            css.append(sel + "{" + f"color-scheme:{'light' if name in LIGHT else 'dark'};" + "".join(f"--{k.replace('.', '-')}:{v[0]};--{CSS_ALIAS[k]}:{v[0]};" for k, v in flat.items()) + "}")
            rs.append(f"pub mod {name}_{level} {{\n    use super::Rgb;\n" + "".join(
                f"    pub const {k.replace('.', '_').replace('-', '_').upper()}: Rgb = [{v[1][0]}, {v[1][1]}, {v[1][2]}];\n" for k, v in flat.items()) + "}\n")
            if level == "normal":
                doc = {"$description": f"Brook theme '{label}'. Generated by theme/build.py; colours in OKLCH with an sRGB hex fallback."}
                doc.update(nest({k: {"$type": "color", "$value": {"colorSpace": "oklch", "components": list(v[2]), "hex": v[0]}} for k, v in flat.items()}))
                doc.update(nest({k: {"$type": t, "$value": ({"value": v, "unit": "px"} if t == "dimension" else v)} for k, (t, v) in FIXED.items()}))
                (OUT / f"brook.{name}.tokens.json").write_text(json.dumps(doc, indent=2) + "\n")
    rs.append("pub mod fixed {\n" + "".join(f"    pub const {k.replace('.', '_').upper()}: f32 = {float(v)};\n" for k, (t, v) in FIXED.items() if t != "fontFamily") +
              "".join(f"    pub const {k.replace('.', '_').upper()}: &str = \"{v[0]}\";\n" for k, (t, v) in FIXED.items() if t == "fontFamily") + "}\n")
    (OUT / "tokens.css").write_text("/* Generated by theme/build.py. Do not edit. */\n" + "\n".join(css) + "\n")
    (OUT / "tokens.rs").write_text("\n".join(rs))
    print(f"themes: {', '.join(THEMES)} x {', '.join(CONTRASTS)}; {len(CHECKS)} contrast checks each; tightest pair is at {worst:.2f}x its floor")
    for f in failed:
        print("  FAIL " + f)
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
