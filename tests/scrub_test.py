#!/usr/bin/env python3
"""Nothing private ships: python tests/scrub_test.py

Fails if any file in the repository (brook.html included) holds:
  - a private or tailnet IP address, a home-network host name, a server path, or a personal email address
  - anything shaped like a secret: API keys, tokens, private keys, or a .env file
(The author's own names and machines are checked by the export script that builds this repository, from a list
that is kept out of it on purpose: even hashed, a short list of names can be guessed and confirmed.)
"""
import re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATTERNS = {     # a few are written with [x] so the export's own scan, which looks for the plain words, passes this file
    "private IP address": r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01])|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7]))\.\d{1,3}\.\d{1,3}\b",
    "dynamic-DNS host": r"\b[\w-]+\.(?:duck[d]ns\.org|ddns\.net|no-ip\.\w+|ts\.net)\b",
    "server path": r"(?:/s[r]v/|/home/[a-z]|[A-Z]:\\{1,2}Users\\{1,2}(?!Public)[A-Za-z]|(?:^|[\"'\s(])\\\\[A-Za-z0-9-]+\\)",   # last one: a network share, \\server\share
    "email address": r"\b[\w.+-]+@(?!example\.(?:com|org)\b|users\.noreply\.github\.com\b)[\w-]+\.[\w.]+\b",
    "API key or token": r"\b(?:sk-[A-Za-z0-9_-]{20,}|sk-ant-[A-Za-z0-9_-]+|ghp_[A-Za-z0-9]{30,}|github_pat_\w{20,}|AKIA[0-9A-Z]{16}|xox[abpr]-[\w-]{10,}|gsk_[A-Za-z0-9]{20,})",
    "private key": r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    "webhook": r"https://(?:discord(?:app)?\.com/api/webhooks|hooks\.slack\.com)/",
}
SKIP_DIRS = {".git", "__pycache__", "node_modules", "libraries", "cache"}     # libraries/: your own scans, never committed
TEXT = {".py", ".js", ".css", ".html", ".md", ".txt", ".json", ".sh", ".bat", ".svg", ".rs", ".toml", ".yml", ".yaml", ""}
hits = []
for f in sorted(ROOT.rglob("*")):
    if not f.is_file() or SKIP_DIRS & set(f.relative_to(ROOT).parts):
        continue
    rel = f.relative_to(ROOT).as_posix()
    if f.name == ".env" or f.name.startswith(".env."):
        hits.append(f"{rel}: a .env file"); continue
    if f.suffix.lower() not in TEXT:
        continue
    text = f.read_text("utf-8", errors="replace")
    for name, rx in ({} if f.resolve() == Path(__file__).resolve() else PATTERNS).items():   # this file holds the patterns themselves
        for m in re.finditer(rx, text):
            hits.append(f"{rel}: {name}: {m.group(0)[:40]!r}")

for x in sorted(set(hits)):
    print("  FAIL " + x)
print("\nScrub check passed: no private addresses, paths or secrets" if not hits else f"\n{len(set(hits))} problem(s): fix them before publishing")
sys.exit(1 if hits else 0)
