#!/usr/bin/env bash
# Render one shot of a fixed-grid scene with the right references, in the right
# Image-N order.
#
#   aiv-render s8-tea en          -> clips/s8-tea.mp4     (prompts/en/s8-tea.txt)
#   aiv-render s8-tea cn          -> clips/s8-tea-cn.mp4  (prompts/cn/s8-tea.txt)
#   aiv-render s8-tea ko          -> clips/s8-tea-ko.mp4  (prompts/ko/s8-tea.txt)
#   aiv-render s8-tea en clips/s8-tea-v2.mp4              (custom output path)
#   aiv-render --check            # print the mapping for every shot, no calls
#
# Which references a shot needs is data: refs.tsv maps shot -> images in Image-N order.
# Wordless beats have no prompts/cn or prompts/ko file and fall back to the English
# prompt, which is exactly how the Mandarin and Korean cuts share them.
set -euo pipefail
# --- ai-video-tools prelude: find the repo, then work in the data folder ------
AIV_REPO="${AIV_REPO:-$(d=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")"); while [ "$d" != / ] && [ ! -f "$d/lib/common.sh" ]; do d=$(dirname "$d"); done; echo "$d")}"
. "$AIV_REPO/lib/common.sh"
aiv_load_project

shot="${1:?shot name, e.g. s8-tea (or --check)}"
lang="${2:-en}"
DURATION="$(aiv_conf duration 5)"
RES="$(aiv_conf resolution 720P)"

# --check: print the resolved prompt, references and output for every shot, no calls
if [ "$shot" = "--check" ]; then
  while read -r s; do
    for l in en cn ko; do
      p="prompts/$l/$s.txt"; o="clips/$s.mp4"
      [ "$l" = cn ] && o="clips/$s-cn.mp4"; [ "$l" = ko ] && o="clips/$s-ko.mp4"
      shared=""; [ ! -f "$p" ] && { p="prompts/en/$s.txt"; shared=" (shared EN)"; }
      printf "%-8s %-12s %-46s -> %s%s\n" "$l" "$s" "$p" "$o" "$shared"
    done
  done < <(grep -o "file '[^']*'" shots.txt | sed "s|file 'clips/||; s|\.mp4'||")
  exit 0
fi

refs_line="$(awk -F'\t' -v k="$shot" '$1==k{print $2; exit}' refs.tsv 2>/dev/null)"
[ -n "$refs_line" ] || { echo "no references for '$shot' in refs.tsv" >&2; exit 1; }

case "$lang" in
  en) prompt="prompts/en/$shot.txt"; out="${3:-clips/$shot.mp4}" ;;
  cn) prompt="prompts/cn/$shot.txt"; out="${3:-clips/$shot-cn.mp4}"
      [ -f "$prompt" ] || prompt="prompts/en/$shot.txt" ;;   # wordless beat: shared
  ko) prompt="prompts/ko/$shot.txt"; out="${3:-clips/$shot-ko.mp4}"
      [ -f "$prompt" ] || prompt="prompts/en/$shot.txt" ;;   # wordless beat: shared
  *) echo "lang must be en|cn|ko" >&2; exit 1 ;;
esac
[ -f "$prompt" ] || { echo "no prompt $prompt" >&2; exit 1; }

mkdir -p clips logs
args=(); for i in $refs_line; do args+=(--image "$i"); done
PYTHONUNBUFFERED=1 "$AIV_PY" "$AIV_REPO/tools/generate.py" "${args[@]}" \
  --prompt-file "$prompt" --duration "$DURATION" --resolution "$RES" --out "$out" \
  2>&1 | tee "logs/render-$(basename "$out" .mp4).log"
