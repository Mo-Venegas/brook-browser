# The DAW Table

"Loads in" and Compare DAWs answer one question per plugin: which of nine DAWs could load it, given each copy's format, its bit depth and the computer's system. The table is `DAWS` in `src/core.js`.

| DAW | Windows | macOS | Linux |
| --- | --- | --- | --- |
| FL Studio | FL, VST2, VST3, CLAP | FL, VST2, VST3, CLAP, AU | |
| Ableton Live | VST2, VST3 | VST2, VST3, AU | |
| Logic Pro | | AU | |
| LMMS | VST2 | | VST2 |
| REAPER | VST2, VST3, CLAP | VST2, VST3, CLAP, AU | VST2, VST3, CLAP, LV2 |
| Bitwig Studio | VST2, VST3, CLAP | VST2, VST3, CLAP | VST2, VST3, CLAP |
| Studio One | VST2, VST3, CLAP | VST2, VST3, CLAP, AU | |
| Cubase | VST3 | VST3 | |
| Waveform | VST2, VST3 | VST2, VST3, AU | VST2, VST3 |

**How sure this is:** only FL Studio's row has been checked against its maker's manual. The others are from general knowledge and should be checked against each DAW's current documentation before you rely on them. Corrections are welcome, with a link to the source. Pro Tools isn't listed because the scanner doesn't look for AAX plugins yet.
