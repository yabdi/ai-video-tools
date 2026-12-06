#!/usr/bin/env bash
# Link the aiv-* commands into ~/.local/bin, after checking what they need.
#
#   ./install.sh                 # check prerequisites, then link
#   ./install.sh --with-asr      # also link tools/asr.py as `asr` (see below)
#   AIV_BIN=~/bin ./install.sh   # link somewhere else
#
# It links rather than copies, so editing the repo changes the commands immediately.
# Nothing here installs Python packages; it tells you what is missing and stops when a
# missing thing would make the commands fail in confusing ways.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="${AIV_BIN:-$HOME/.local/bin}"
WITH_ASR=0
for a in "$@"; do
  case "$a" in
    --with-asr) WITH_ASR=1 ;;
    -h|--help) sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "install.sh: unknown option $a" >&2; exit 2 ;;
  esac
done

missing=0
ok()   { printf '  ok    %s\n' "$1"; }
warn() { printf '  WARN  %s\n' "$1"; }
bad()  { printf '  MISS  %s\n' "$1"; missing=$((missing + 1)); }

echo "== what the commands need"

# ffmpeg does every cut, mix and measurement; without it almost nothing runs.
if command -v ffmpeg >/dev/null 2>&1 && command -v ffprobe >/dev/null 2>&1; then
  ok "ffmpeg $(ffmpeg -version 2>/dev/null | head -1 | awk '{print $3}') and ffprobe"
else
  bad "ffmpeg/ffprobe — apt install ffmpeg (or your platform's equivalent)"
fi

# python3 only needs to exist to CREATE the venv; the commands run the venv's python.
if command -v python3 >/dev/null 2>&1; then
  pyver="$(python3 -c 'import sys;print("%d.%d"%sys.version_info[:2])' 2>/dev/null)"
  case "$pyver" in
    3.1[0-9]) ok "python3 $pyver" ;;
    *) warn "python3 $pyver — 3.10+ is what this has been run on" ;;
  esac
else
  bad "python3"
fi

if [ -x "$REPO/.venv/bin/python" ]; then
  ok "venv: $("$REPO/.venv/bin/python" -V 2>&1)"
  if "$REPO/.venv/bin/python" -c 'import numpy, PIL' >/dev/null 2>&1; then
    ok "venv imports numpy + Pillow"
  else
    warn "venv exists but cannot import numpy/Pillow — run: .venv/bin/python -m pip install -r requirements.txt"
  fi
else
  warn "no .venv yet. Create it with:
          python3 -m venv .venv
          .venv/bin/python -m pip install -r requirements.txt"
fi

# The verification and subtitle lanes shell out to `asr` (tools/asr.py in this repo).
if command -v asr >/dev/null 2>&1; then
  ok "asr: $(command -v asr)"
elif [ "$WITH_ASR" = "1" ]; then
  echo "  ..    asr not on PATH; linking this repo's tools/asr.py because you asked"
else
  warn "asr is not on PATH — aiv-verify, aiv-levels, aiv-mix and aiv-subs will fail.
          It is tools/asr.py here. Either:
            ./install.sh --with-asr            (links it, needs requirements-asr.txt)
          or point it at your own transcriber with the same CLI."
fi

echo
echo "== linking"
mkdir -p "$BIN_DIR"
n=0
for f in "$REPO"/bin/*; do
  ln -sfn "$f" "$BIN_DIR/$(basename "$f")"
  n=$((n + 1))
done
echo "  linked $n commands into $BIN_DIR"

if [ "$WITH_ASR" = "1" ] && ! command -v asr >/dev/null 2>&1; then
  ln -sfn "$REPO/tools/asr.py" "$BIN_DIR/asr"
  echo "  linked asr -> tools/asr.py (needs requirements-asr.txt in the interpreter it runs under)"
fi

case ":$PATH:" in
  *":$BIN_DIR:"*) echo "  PATH: ok" ;;
  *) echo "  PATH: $BIN_DIR is NOT on your PATH — add it, or the commands are invisible" ;;
esac

echo
if [ "$missing" -gt 0 ]; then
  echo "install.sh: $missing required thing(s) missing (above). Commands are linked, but will fail." >&2
  exit 1
fi
echo "Ready. Try the templates:"
echo "  cd examples/first-scene && aiv-info && aiv-score && aiv-build"
echo "  cd examples/music-loop && ./make-demo.sh && aiv-beats && aiv-build"
