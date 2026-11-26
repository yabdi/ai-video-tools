# shellcheck shell=bash
# lib/common.sh — shared prelude for every ai-video-tools command.
#
# Two entry points:
#
#   aiv_load_repo      sets AIV_REPO and AIV_PY. Generic generators need nothing else.
#   aiv_load_project   also resolves the project profile, exports AIV_TOOLS (where that
#                      project's scripts live) and cd's into the data directory.
#
# A project folder — a scene, Film/06_assembly, adult/scene-01 — holds the media,
# prompts and data files, plus a one-line `.aiv` file naming its script set:
#
#     $ cat ~/my-ai-video/"scene 7"/.aiv
#     scene/scene-7
#
# The scripts stay in this repo and are written against CWD-relative paths
# (`clips/`, `beats.tsv`, `final.mp4`), so aiv_load_project cd's into the data
# folder before anything runs. That is why moving them out of the working tree
# changed no path logic inside them.

aiv_die() { printf 'aiv: %s\n' "$*" >&2; exit 1; }

aiv_load_repo() {
  if [ -z "${AIV_REPO:-}" ]; then
    local d
    d="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
    while [ "$d" != "/" ] && [ ! -f "$d/lib/common.sh" ]; do d="$(dirname "$d")"; done
    [ -f "$d/lib/common.sh" ] || aiv_die "cannot locate the ai-video-tools repo root (set AIV_REPO)"
    AIV_REPO="$d"
  fi
  export AIV_REPO

  if [ -z "${AIV_PY:-}" ]; then
    if [ -x "$AIV_REPO/.venv/bin/python" ]; then
      AIV_PY="$AIV_REPO/.venv/bin/python"
    else
      AIV_PY="$(command -v python3 || true)"
    fi
  fi
  [ -n "$AIV_PY" ] || aiv_die "no python interpreter found (set AIV_PY)"
  export AIV_PY
}

aiv_load_project() {
  aiv_load_repo

  AIV_DIR="${AIV_DIR:-$PWD}"
  [ -d "$AIV_DIR" ] || aiv_die "no such data directory: $AIV_DIR"
  [ -f "$AIV_DIR/.aiv" ] ||
    aiv_die "$AIV_DIR has no .aiv profile — run inside a project folder, or set AIV_DIR"

  local profile
  profile="$(tr -d '[:space:]' < "$AIV_DIR/.aiv")"
  [ -n "$profile" ] || aiv_die "$AIV_DIR/.aiv is empty"

  AIV_PROFILE="$profile"
  AIV_TOOLS="$AIV_REPO/$profile"
  [ -d "$AIV_TOOLS" ] || aiv_die "profile '$profile' is missing under $AIV_REPO"
  AIV_BUILD_SH="$AIV_TOOLS/build.sh"

  export AIV_DIR AIV_PROFILE AIV_TOOLS AIV_BUILD_SH
  cd "$AIV_DIR" || aiv_die "cannot cd to $AIV_DIR"
}

# aiv_exec <script-name-in-profile> [args…] — run the current profile's script of that
# name, choosing the interpreter by extension, and failing with a clear message when
# this particular episode does not have it (scene 2 has no levels.py, scene 6 has no
# mkmix.py, and so on).
aiv_exec() {
  local name="$1"; shift
  local target="$AIV_TOOLS/$name"
  # shared scripts (levels.py, analyze_audio.py) live in scene/ and serve every lane
  [ -e "$target" ] || target="$AIV_REPO/scene/$name"
  [ -e "$target" ] ||
    aiv_die "profile '$AIV_PROFILE' has no '$name' — that command does not apply to this project"
  case "$name" in
    *.py) exec "$AIV_PY" "$target" "$@" ;;
    *)    exec "$target" "$@" ;;
  esac
}

# aiv_conf <key> [default] — read `key=value` from the project's build.conf, so one
# implementation serves every episode and only the numbers differ.
aiv_conf() {
  local key="$1" def="${2:-}" v
  v="$(awk -F'=' -v k="$key" '$1==k{sub(/^[^=]*=/,""); print; exit}' \
        "$AIV_DIR/build.conf" 2>/dev/null)"
  printf '%s' "${v:-$def}"
}

# aiv_gain <beat> — the per-beat static gain from gains.tsv (default 0dB). The table
# is data, not code: aiv-levels --write regenerates it after a re-take.
aiv_gain() {
  local key="$1" g
  g="$(awk -F'\t' -v k="$key" '$1==k{print $2; found=1; exit} END{if(!found) print ""}' \
        "$AIV_DIR/gains.tsv" 2>/dev/null)"
  printf '%s' "${g:-0dB}"
}
