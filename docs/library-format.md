# The Library File

The scanner writes one JSON file per computer. Its shape is fixed by `schema/library.schema.json` (JSON Schema, draft 2020-12), and `tests/contract_test.py` checks every library it can find against it.

- `app` is always `"brook"`; `schema` is `1`.
- `scans` lists each scan: computer name, system, scanner version, when it ran, each folder it checked (and whether that folder existed), and whether FL Studio's database was found.
- `plugins` holds one record per plugin: `id` (its cleaned, lower-case name), `name`, `vendor`, `kind` (instrument, effect or unknown), `formats`, `bitness`, `version`, `sources` (where each of those came from), `categories` and `tags` (each with its trust level and source), and `locations` (every copy, with computer, format, path, bitness, size and date).

**Golden case.** `tests/contract_test.py` also scans a fake plugin tree (`tests/make_fixture.py`) and compares the result with `tests/golden/fixture_scan.json`. Anything that reads or writes this format, such as a port of the scanner to another language, should give the same answer on the same tree.

**Privacy.** A library file lists your plugins and the folders they're in, which can include your user name. Share it only with people you'd show that to.
