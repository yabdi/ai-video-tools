#!/usr/bin/env bash
# Link the aiv-* commands into ~/.local/bin and report anything missing.
#
#   ./install.sh              # link into ~/.local/bin
#   AIV_BIN=~/bin ./install.sh
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="${AIV_BIN:-$HOME/.local/bin}"

mkdir -p "$BIN_DIR"
n=0
for f in "$REPO"/bin/*; do
  ln -sfn "$f" "$BIN_DIR/$(basename "$f")"
  n=$((n + 1))
done
echo "linked $n commands into $BIN_DIR"

case ":$PATH:" in
  *":$BIN_DIR:"*) echo "PATH: ok — run 'aiv-info' inside a project folder" ;;
  *) echo "WARNING: $BIN_DIR is not on PATH; add it, then run 'aiv-info'" ;;
esac

if [ -x "$REPO/.venv/bin/python" ]; then
  echo "python: $("$REPO/.venv/bin/python" -V 2>&1)"
else
  cat <<'EOF'
python: no .venv yet. Create it with:

    python3 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt

make_video_local.py (aiv-local) does not use this venv — it runs in ~/.venvs/video.
EOF
fi
