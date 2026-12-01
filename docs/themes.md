# Themes and Colour

Every colour comes from `theme/build.py`, and nowhere else. A theme is three inputs: a base tint (hue and how much of it), an accent, and a contrast level. Each colour role (page, panel, card, text, accent, the instrument and effect marks) is worked out from those in OKLCH.

The build checks 30 colour pairs per theme against WCAG contrast floors (4.5:1 for text, 3:1 for control outlines) and fails if any miss. It writes:

| File | For |
| --- | --- |
| `theme/out/tokens.css` | the browser page |
| `theme/out/brook.<theme>.tokens.json` | Design Tokens (DTCG format), for design tools |
| `theme/out/tokens.rs` | Rust constants, for a native app |

Roles are named by job (`surface.panel`, `text.secondary`, `accent.fill`), so a new theme never needs a code change.

**The themes:** Back Room (the default dark), Graphite (neutral dark), Wine (warm dark) and Paper (light). The first visit follows your system's light or dark setting. Each has a High contrast level. Hover effects only apply with a mouse, so a tapped button doesn't stay lit on a touch screen.

**Rules the look keeps:** one accent, used only for what's selected or the main action; instrument and effect colours are small marks, never fills; the plugin's own picture is the colour on the page.
