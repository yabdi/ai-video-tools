#!/usr/bin/env bash
# Frame-locked chain on the Venice MiniMax H3 Chili I2V lane.
#
# Each take OPENS on the previous take's last frame (image_url) and may CLOSE on a
# chosen end frame (end_image_url) — a hard positional lock at both ends. This is the
# continuity fix for the Venice lane: the reference-to-video variant has no lock
# between separate calls, so every take rebuilds the room.
#
#   ./chain-i2v.sh --first "scene 7/samples/flat_living.jpg" --steps chain.tsv
#   ./chain-i2v.sh --first clips/s01.mp4 --steps chain.tsv --dry-run
#
# chain.tsv — TAB separated, 3 or 4 columns, '#' starts a comment line:
#   out                   duration  prompt-file            [end-image]
#   clips/s01.mp4         6         prompts/en/s01.txt     -
#   clips/s02.mp4         6         prompts/en/s02.txt     plates/door.jpg
#
# Verified against the live API 2026-11-24:
#   - the I2V variant's quote matches the charge to the cent (4 s $0.13, 6 s $0.21);
#     the R2V variant's does not, so never budget the R2V lane from its quote;
#   - send NO aspect_ratio — the ratio follows the first image;
#   - 4–15 s in 1 s steps, 768P only, native audio always on, no voice reference;
#   - a chained join lands ~35 dB, not the ~42 dB a Wan chain gives: the geometry is
#     held, the fine detail is re-rendered through the VAE. Hence the default floor.
set -euo pipefail

# The working tree, not the script location: run this from ~/my-ai-video.
ROOT="${AIV_DIR:-$PWD}"
BASE="https://api.venice.ai/api/v1"
MODEL="minimax-h3-chili-image-to-video"
WORK="$ROOT/.chain-i2v"
mkdir -p "$WORK"
LOG="$WORK/chain.log"
: > "$LOG"

RES="768P"
# 32, not the 35 a Wan chain uses: H3 re-renders the handed-over frame through its
# VAE, so a perfectly good join measures 33–35 dB. At 35 this warning fires on every
# take and stops being read — judge the cut side by side, not by the number.
MIN_PSNR="32"
POLL_TRIES=48
POLL_SLEEP=10
FIRST=""
STEPS=""
DRY=""

say() { echo "$(date '+%H:%M:%S') $*" | tee -a "$LOG"; }
die() { say "FATAL: $*"; exit 1; }

usage() { sed -n '2,26p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }

while [ $# -gt 0 ]; do
  case "$1" in
    --first)    FIRST="${2:?}"; shift 2;;
    --steps)    STEPS="${2:?}"; shift 2;;
    --res)      RES="${2:?}"; shift 2;;
    --min-psnr) MIN_PSNR="${2:?}"; shift 2;;
    --dry-run)  DRY=1; shift;;
    -h|--help)  usage 0;;
    *)          die "unknown argument: $1  (try --help)";;
  esac
done
[ -n "$FIRST" ] || usage 1
[ -n "$STEPS" ] || usage 1
[ -f "$FIRST" ] || die "no such first frame: $FIRST"
[ -f "$STEPS" ] || die "no such step list: $STEPS"

KEY="$(grep -h -E '^VENICE_API_KEY=' "$HOME/.config/venice/.env" 2>/dev/null | head -1 | cut -d= -f2- | tr -d '"'"'"'')"
[ -n "$KEY" ] || KEY="${VENICE_API_KEY:-}"
[ -n "$KEY" ] || die "no VENICE_API_KEY (env or ~/.config/venice/.env)"

balance() {
  curl -sS -H "Authorization: Bearer $KEY" "$BASE/api_keys/rate_limits" \
    | jq -r '.data.balances.USD // "unavailable"' 2>/dev/null || echo unavailable
}

# ---- first frame -> lossless PNG ------------------------------------------------
# A q3 JPEG costs nothing in PSNR on its own (42.8 dB) but is pointless degradation
# at the exact frame the model reconstructs, so always hand it a PNG.
frame_png() { # <image-or-video> <out.png>
  case "$1" in
    *.mp4|*.mov|*.webm) ffmpeg -v error -y -sseof -0.1 -i "$1" -frames:v 1 -pix_fmt rgb24 "$2";;
    *)                  ffmpeg -v error -y -i "$1" -frames:v 1 -pix_fmt rgb24 "$2";;
  esac
}

geom() { ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0 "$1"; }

psnr() { # <a> <b> <w> <h>
  ffmpeg -hide_banner -loglevel info -i "$1" -i "$2" \
    -lavfi "[0:v]scale=$3:$4[a];[1:v]scale=$3:$4[b];[a][b]psnr" -f null - 2>&1 \
    | grep -oi 'average:[0-9.]*' | head -1 | cut -d: -f2
}

quote_cost() { # <duration> -> quote or empty
  curl -sS -X POST "$BASE/video/quote" \
    -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
    -d "$(jq -nc --arg m "$MODEL" --arg d "$1s" --arg r "$RES" '{model:$m,duration:$d,resolution:$r}')" \
    | jq -r '.quote // empty' 2>/dev/null || true
}

# ---- plan ----------------------------------------------------------------------
FRAME="$WORK/first.png"
frame_png "$FIRST" "$FRAME"
read -r FW FH <<<"$(geom "$FRAME" | tr ',' ' ')"
SHORT=$(( FW < FH ? FW : FH ))
awk -v a="$FW" -v b="$FH" -v s="$SHORT" 'BEGIN{
  if (s < 256) { print "first frame short side is " s " px; the model needs >= 256"; exit 1 }
  r = a / b; if (r < 0.4 || r > 2.5) { print "first frame aspect " r " is outside 0.4-2.5"; exit 1 }
}' || die "first frame rejected: $FRAME"

mapfile -t LINES < <(grep -v -E '^\s*(#|$)' "$STEPS")
[ "${#LINES[@]}" -gt 0 ] || die "no steps in $STEPS"

[ -n "$DRY" ] && say "DRY RUN — nothing is queued, quotes only"
say "model $MODEL  ${RES}  ${FW}x${FH}  ${#LINES[@]} step(s)  from $FIRST"
BAL0=$(balance); [ -n "$DRY" ] || say "balance before: \$$BAL0"

# ---- run -----------------------------------------------------------------------
SENT="$FRAME"
i=0
for line in "${LINES[@]}"; do
  i=$(( i + 1 ))
  IFS=$'\t' read -r out dur prompt end <<<"$line"
  [ -n "${out:-}" ] && [ -n "${dur:-}" ] && [ -n "${prompt:-}" ] || die "step $i: need out<TAB>duration<TAB>prompt"

  case "$dur" in ''|*[!0-9]*) die "step $i: duration must be whole seconds, got '$dur'";; esac
  [ "$dur" -ge 4 ] && [ "$dur" -le 15 ] || die "step $i: duration $dur outside 4–15 s"
  [ -f "$prompt" ] || die "step $i: no such prompt file: $prompt"
  [ -z "${end:-}" ] || [ "$end" = "-" ] || [ -f "$end" ] || die "step $i: no such end image: $end"

  COST=$(quote_cost "$dur")
  say "== step $i/${#LINES[@]}  $out  ${dur}s  quote \$${COST:-?}"
  if [ "$i" -eq 1 ]; then say "   from $(basename "$SENT")"; else say "   from the previous take's last frame"; fi

  if [ -n "$DRY" ]; then continue; fi

  # Payload goes through FILES, never argv: a 768x1024 PNG is ~1.5 MB (2 MB base64)
  # and Linux caps a single argument at 128 KB, so `jq --arg` and `curl -d` both die
  # with "Argument list too long". --rawfile reads the content; --data-binary @ sends it.
  base64 -w0 "$SENT" > "$WORK/b64-$i.txt"
  PAYLOAD="$WORK/payload-$i.json"
  jq -nc --arg m "$MODEL" --arg d "${dur}s" --arg r "$RES" \
    --rawfile p "$prompt" --rawfile b64 "$WORK/b64-$i.txt" \
    '{model:$m, prompt:($p | sub("\\n+$";"")), duration:$d, resolution:$r,
      image_url:("data:image/png;base64," + $b64)}' > "$PAYLOAD"

  if [ -n "${end:-}" ] && [ "$end" != "-" ]; then
    frame_png "$end" "$WORK/end-$i.png"
    base64 -w0 "$WORK/end-$i.png" > "$WORK/end-$i.b64"
    jq --rawfile e "$WORK/end-$i.b64" \
      '. + {end_image_url: ("data:image/png;base64," + $e)}' "$PAYLOAD" \
      > "$WORK/payload-$i.tmp"
    mv "$WORK/payload-$i.tmp" "$PAYLOAD"
  fi

  status=""; body=""
  for attempt in 1 2 3 4; do
    resp=$(curl -sS -X POST "$BASE/video/queue" \
      -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
      --data-binary @"$PAYLOAD" -w $'\n%{http_code}' || true)
    status="${resp##*$'\n'}"; body="${resp%$'\n'*}"
    case "$status" in
      200) break;;
      "") say "   connection dropped (attempt $attempt)"; sleep $(( 5 * attempt ));;
      429|500|502|503|504) say "   retryable HTTP $status (attempt $attempt)"; sleep $(( 5 * attempt ));;
      *) die "step $i: queue rejected HTTP $status: $body";;
    esac
  done
  [ "$status" = "200" ] || die "step $i: queue failed after retries"
  QID=$(jq -r '.queue_id // empty' <<<"$body")
  [ -n "$QID" ] || die "step $i: no queue_id in $body"
  say "   queued $QID"

  mkdir -p "$(dirname "$out")"
  PART="$WORK/part-$i.mp4"; OK=""
  for t in $(seq 1 "$POLL_TRIES"); do
    CT=$(curl -sS -X POST "$BASE/video/retrieve" \
      -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
      -d "$(jq -nc --arg m "$MODEL" --arg q "$QID" '{model:$m,queue_id:$q}')" \
      -o "$PART" -w '%{content_type}' 2>/dev/null || true)
    case "$CT" in
      video/mp4*) OK=1; break;;
    esac
    if [ -s "$PART" ] && jq -e '.error' "$PART" >/dev/null 2>&1; then
      die "step $i: retrieve error: $(cat "$PART")"
    fi
    sleep "$POLL_SLEEP"
  done
  [ -n "$OK" ] || die "step $i: still processing after $(( POLL_TRIES * POLL_SLEEP ))s (queue_id $QID)"
  mv "$PART" "$out"

  DUR_REAL=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$out")
  say "   wrote $out  (${DUR_REAL}s)"

  # join check: the frame we handed over vs the frame the take opened on
  ffmpeg -v error -y -i "$out" -frames:v 1 "$WORK/f0-$i.png"
  P=$(psnr "$SENT" "$WORK/f0-$i.png" "$FW" "$FH")
  say "   join PSNR ${P:-?} dB  (floor $MIN_PSNR)"
  awk -v p="${P:-0}" -v m="$MIN_PSNR" 'BEGIN{ exit (p+0 < m+0) }' \
    || say "   WARNING: join under ${MIN_PSNR} dB — check the cut side by side"

  # next take opens on this one's last frame, as PNG
  SENT="$WORK/f$i.png"
  ffmpeg -v error -y -sseof -0.1 -i "$out" -frames:v 1 -pix_fmt rgb24 "$SENT"
done

if [ -z "$DRY" ]; then
  BAL1=$(balance)
  say "done. balance after: \$$BAL1"
  awk -v a="$BAL0" -v b="$BAL1" 'BEGIN{ if (a+0>0 && b+0>0) printf "spent: $%.4f\n", a-b }' | tee -a "$LOG"
fi
