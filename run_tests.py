#!/usr/bin/env python3
"""Every check, in order, with one command:  python run_tests.py [--shots]

1. build.py          builds brook.html (and fails if a theme colour misses its contrast floor)
2. contract_test.py  the library file format, and a golden scan of a fake plugin tree
3. scrub_test.py     nothing private and nothing secret anywhere in the repository
4. app_test.py       the app in a real browser (needs Playwright; skipped with a note if it isn't installed)
"""
import importlib.util, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
steps = [["build.py"], ["tests/contract_test.py"], ["tests/scrub_test.py"]]
if importlib.util.find_spec("playwright"):
    steps.append(["tests/app_test.py"] + (["--shots"] if "--shots" in sys.argv else []))
else:
    print("note: Playwright isn't installed, so the browser test is skipped (pip install playwright && playwright install chromium)\n")
for step in steps:
    print(f"== {step[0]}")
    if subprocess.run([sys.executable, str(ROOT / step[0])] + step[1:]).returncode:
        sys.exit(f"\nStopped: {step[0]} failed.")
    print()
print("Everything passed.")
