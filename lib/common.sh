# shellcheck shell=bash
# lib/common.sh — shared prelude for every ai-video-tools command.
#
# Two entry points:
#
#   aiv_load_repo      sets AIV_REPO and AIV_PY. Generic generators need nothing else.
#   aiv_load_project   also resolves the project profile, exports AIV_TOOLS (where that
#                      project's scripts live) and cd's into the data directory.
#
# A project folder — a scene, or Film/06_assembly — holds the media,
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

# aiv_plugin_roots — repo roots that may provide a lane this repo does not ship.
#
# Public lanes live here. Anything else (a private or policy-restricted lane) is a plugin:
# a separate repo with its own lib/ and its own lane folders, linked in as
#   plugins/<name> -> /path/to/that-repo
# so a clone of this repo stays drama-only while the commands still serve those profiles.
# $AIV_PLUGINS overrides the search: a colon-separated list of repo roots.
aiv_plugin_roots() {
  if [ -n "${AIV_PLUGINS:-}" ]; then
    printf '%s\n' "$AIV_PLUGINS" | tr ':' '\n'
    return 0
  fi
  local d
  for d in "$AIV_REPO"/plugins/*; do
    [ -e "$d" ] || continue
    printf '%s\n' "$d"
  done
}

# aiv_series_name — the name on the title and share cards. Data, not code: build.conf
# `series=`. Falls back to a neutral placeholder so a project without one still renders.
aiv_series_name() {
  local name
  name="$(aiv_conf series 2>/dev/null || true)"
  printf '%s\n' "${name:-TITLE}"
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
  AIV_PLUGIN=""
  AIV_TOOLS="$AIV_REPO/$profile"

  # A lane this repo ships wins. Otherwise look for a plugin that provides it. AIV_REPO
  # stays pointed at the running repo on purpose: the lane's scripts find the prelude by
  # walking up to lib/common.sh, and shared code (levels.py, scores) lives here, not there.
  if [ ! -d "$AIV_TOOLS" ]; then
    local root
    while IFS= read -r root; do
      [ -n "$root" ] || continue
      if [ -d "$root/$profile" ]; then
        AIV_PLUGIN="$root"
        AIV_TOOLS="$root/$profile"
        break
      fi
    done <<EOF
$(aiv_plugin_roots)
EOF
  fi

  [ -d "$AIV_TOOLS" ] ||
    aiv_die "profile '$profile' is not in $AIV_REPO and no plugin provides it
  — link a plugin repo into $AIV_REPO/plugins/, or set AIV_PLUGINS to a colon-separated list of plugin roots"
  AIV_BUILD_SH="$AIV_TOOLS/build.sh"

  export AIV_DIR AIV_PROFILE AIV_TOOLS AIV_BUILD_SH AIV_PLUGIN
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
  # an inline comment is a comment: `punch=0.85   # why` must read as 0.85, not as the
  # whole tail — three lanes' builders and the python helpers all go through here
  v="$(printf '%s' "$v" | sed -e 's/[[:space:]]\+#.*$//' -e 's/[[:space:]]*$//')"
  printf '%s' "${v:-$def}"
}

# aiv_price <model> <resolution> — USD per second from lib/prices.tsv, or empty.
# A dated snapshot for printing an estimate before a batch; never a substitute for the
# provider's own quote.
aiv_price() {
  awk -F'\t' -v m="$1" -v r="$2" '!/^#/ && $1==m && $2==r {print $3; exit}' \
    "$AIV_REPO/lib/prices.tsv" 2>/dev/null
}

# aiv_gain <beat> — the per-beat static gain from gains.tsv (default 0dB). The table
# is data, not code: aiv-levels --write regenerates it after a re-take.
aiv_gain() {
  local key="$1" g
  g="$(awk -F'\t' -v k="$key" '$1==k{print $2; found=1; exit} END{if(!found) print ""}' \
        "$AIV_DIR/gains.tsv" 2>/dev/null)"
  printf '%s' "${g:-0dB}"
}
