#!/bin/sh
# Brook scanner for macOS and Linux:  sh scan.sh [--add DIR] [--survey]
cd "$(dirname "$0")" || exit 1

find_python() {
  for c in python3 python; do
    if "$c" -c 'import sys; sys.exit(sys.version_info < (3, 8))' >/dev/null 2>&1; then PY=$c; return 0; fi
  done
  return 1
}

if ! find_python; then
  echo "Brook's scanner needs Python 3, and this computer doesn't have it yet."
  CMD=""
  if command -v brew >/dev/null 2>&1; then CMD="brew install python"
  elif command -v apt-get >/dev/null 2>&1; then CMD="sudo apt-get install -y python3"
  elif command -v dnf >/dev/null 2>&1; then CMD="sudo dnf install -y python3"
  elif command -v pacman >/dev/null 2>&1; then CMD="sudo pacman -S --noconfirm python"
  elif command -v zypper >/dev/null 2>&1; then CMD="sudo zypper install -y python3"
  fi
  if [ -z "$CMD" ]; then
    echo "Get it from https://www.python.org/downloads/ and run this again."
    exit 1
  fi
  printf 'Install it now with "%s"? [y/N] ' "$CMD"
  read -r answer
  case "$answer" in
    y|Y|yes|Yes) $CMD || { echo "The install didn't finish. Nothing else was changed."; exit 1; } ;;
    *) echo "Nothing installed. To do it yourself: $CMD"; exit 1 ;;
  esac
  find_python || { echo "Python was installed but isn't on the PATH yet. Open a new terminal and run this again."; exit 1; }
fi

"$PY" scanner/brook_scan.py "$@" || exit 1
echo
echo "Now open brook.html in your browser, press Add Library, and pick the file named above."
