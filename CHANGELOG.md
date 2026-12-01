# Changelog

Version numbers go major.minor.patch, and no part reaches two digits: 0.9.9 is followed by 1.0.0.

## 0.1.0 (2026-12-01)

First public version.

- **Scanner** (Python 3.8+, no other dependencies): finds VST2, VST3, CLAP, LV2 and Audio Unit plugins and FL Studio's own, reads what each says about itself, and writes one library file per computer. Read-only: it never loads or runs a plugin.
- **Browser** (`brook.html`, one offline file): the Shelf with plugin pictures, List with click-to-sort columns and a find box per column, and Compare DAWs. One to three filter bars that narrow left to right. Split the shelf by type, category, maker, DAW, format or installer.
- Shows how old each scan is and which folders were and weren't checked.
- Four themes (three dark, one light) and a high-contrast level, generated from three inputs each and contrast-checked at build time.
- A made-up demo library, a library format with a JSON Schema, and tests that run with one command.
