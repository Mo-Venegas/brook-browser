# How It Works

Brook has two parts that never talk to the internet.

**The scanner** (`scanner/brook_scan.py`) looks in the standard plugin folders for your system, plus any folder you add with `--add`. For each file it reads only what the file says about itself: a VST3's `moduleinfo.json`, a Windows file's version details and exported functions (to tell a plugin from an ordinary library), an LV2 manifest, a Mac bundle's `Info.plist`, and FL Studio's plugin database if it finds one. It never loads or runs a plugin. Files it has seen before (same size and date) come from a cache, so a second scan is quick.

It groups every copy of a plugin into one record (the VST2, VST3 and CLAP builds of one synth are one plugin) and writes `libraries/brook_library_<computer>.json`, with a plain-text report beside it.

**The browser** (`brook.html`) is one file with everything inside it. Add a library file and it is kept in your browser's storage. Add the files from several computers and a plugin you have on two of them shows up once, with both locations. Adding a new scan of a computer replaces that computer's old one and nothing else.

**Where facts come from.** Every fact keeps its source, and stronger sources win: your own tags, then the plugin's own data, then text found inside the file, then the built-in table of known plugins (`data/known_plugins.txt`). The details panel says which one each fact came from.

**What it doesn't know.** If a folder didn't exist or FL Studio's database wasn't found, the data chip in the header says so. An empty result there means "not checked", not "nothing installed".
