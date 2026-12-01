# Brook

*A working title (the names here are placeholders).* **Every audio plugin you own, on one shelf.** Brook finds the plugins on your computers (VST2, VST3, CLAP, LV2, Audio Units and FL Studio's own) and lets you browse them by their pictures, filter them by type, category, maker and format, and see which DAWs can load each one.

![The shelf, filtered to instruments, with one plugin's details open](media/shelf-dark.png)

## What it does

- **A shelf of plugin pictures.** Most people recognise a plugin by how it looks, so the picture is the tile. On Windows with FL Studio, the scanner collects the thumbnails FL already made; anything without one gets a plain placeholder.
- **Filters that chain.** Up to three filter bars, side by side. Each bar is narrowed by the ones to its left, so you can pick a maker in the first and see only that maker's categories in the second.
- **Sorting on the thing itself.** In List mode, click a column header to sort and type in the box under it to filter: `verb` contains, `fab*` starts with, `=OTT` exactly, `!fruity` leaves out, `a, b` either.
- **Which DAW loads what.** Compare DAWs shows nine DAWs side by side, worked out from each copy's format, bit depth and system. (See [The DAW Table](docs/daw-table.md) for how sure that is.)
- **Several computers, one list.** Scan each computer and add each file. A plugin on two machines is one record with both locations.
- **Honest about its data.** The header says how old each scan is; its menu lists the folders that were checked and the ones that weren't there.
- **Readable.** Three dark themes and a light one, each with a High contrast level, generated from three inputs and checked against WCAG contrast at build time.

![List mode in the light theme, sorted by maker](media/list-light.png)

## Try it

```sh
git clone https://github.com/Mo-Venegas/brook-browser.git && cd brook-browser
python3 tests/make_demo.py      # optional: rebuilds the made-up demo library
```

Then open `brook.html` in any browser and press **Try the Demo**. The demo is a made-up library of 140 invented plugins on two invented computers.

## Use it on your own plugins

You need Python 3.8 or newer for the scanner, nothing else. The browser page works offline.

1. Download this repository (Code, Download ZIP) and unzip it anywhere.
2. Run the scanner:
   - **Windows:** double-click `Scan (Windows).bat`. If Python is missing it asks before installing it.
   - **macOS or Linux:** `sh scan.sh`
3. It writes `libraries/brook_library_<computer>.json` and opens `brook.html`. Press **Add Library** and pick that file, or drop it on the page.

Scan again whenever you install or remove plugins and add the new file; it replaces that computer's old scan. Plugins in an unusual folder: run the scanner once with `--add "D:\My Plugins"` and it remembers. `--help` lists the other options.

**Privacy:** the scanner only reads files and never loads or runs a plugin. Nothing is sent anywhere. The library file lists your plugins and their folders, which can include your user name, so share it only with people you'd show that to.

## Check it

```
python run_tests.py
```

That builds `brook.html`, checks the library format against `schema/library.schema.json` and a golden scan of a fake plugin tree, checks that no private names, addresses or secrets are in the repository, and drives the app in a real browser (with Playwright, if installed). See [How It Works](docs/how-it-works.md), [The Library File](docs/library-format.md) and [Themes and Colour](docs/themes.md).

## How this was built

Designed and directed by Mo-Venegas, written with Claude (Anthropic's AI) in Claude Code. My part was the brief, the judgment calls and the reviews: I tried each version on my own 252-plugin library, rejected the first one ("I don't think I'm big into this"), compared three different design concepts, and asked for the filter bars, the column sorting and the pictures that are in it now. Claude wrote the code and the tests, and was held to rules written down as it went: every fact keeps its source, the build fails on a colour that's too faint, and nothing private can reach the repository.

**What broke along the way:**
- The first real scan marked all 141 of FL Studio's own plugins as missing, because FL writes their paths with a placeholder (`%FLPath%`) that the scanner took literally. The fake test tree had been written to match the scanner's assumptions, so it couldn't catch that; only a real scan did.
- One plugin was listed twice: FL pointed into the inside of a VST3 bundle the scanner had already counted.
- FL's category folders were read as favourites.

All three are fixed, and old scans are repaired when they're added.

## Licence

MIT; see [LICENSE](LICENSE). The two fonts inside `brook.html`, Bricolage Grotesque and DM Mono, are under the SIL Open Font License; see `fonts/`.
