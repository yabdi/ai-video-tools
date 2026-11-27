#!/usr/bin/env bash
# instrument-check.sh — Phase 1.5 of the tooling decision (docs/tooling-decision/README.md).
#
# The trial in that plan is graded with tools that live on this machine, so a system
# upgrade can break the measurement without touching the plan. This checks the
# instruments. It is read-only and safe to re-run at any time.
#
#   ./instrument-check.sh          # fast: versions, imports, filters, CLI
#   ./instrument-check.sh --deep   # also runs `aiv-verify` in a scratch copy (~1-2 min)
#
# Exit code: 0 when nothing FAILs. WARNs do not fail the run.
set -uo pipefail

REPO="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../.." && pwd)"
DATA="${AIV_SCENE:-$HOME/my-ai-video/scene 5}"
DEEP=0
[ "${1:-}" = "--deep" ] && DEEP=1

fails=0
warns=0
pass() { printf '  PASS  %s\n' "$1"; }
warn() { printf '  WARN  %s\n' "$1"; warns=$((warns + 1)); }
fail() { printf '  FAIL  %s\n' "$1"; fails=$((fails + 1)); }

section() { printf '\n%s\n' "== $1"; }

section "host and driver"
uname -r | grep -q . && pass "kernel $(uname -r)" || fail "cannot read kernel"
if [ -f /var/run/reboot-required ]; then
  warn "reboot pending — the running kernel/driver may not be the installed one"
else
  pass "no reboot pending"
fi
if command -v nvidia-smi >/dev/null 2>&1; then
  gpu="$(nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader 2>/dev/null | head -1)"
  if [ -n "$gpu" ]; then
    pass "gpu: $gpu"
    cuda="$(nvidia-smi 2>/dev/null | grep -oE 'CUDA Version: [0-9.]+' | head -1)"
    [ -n "$cuda" ] && pass "$cuda"
  else
    warn "nvidia-smi present but reports no GPU"
  fi
else
  warn "no nvidia-smi — local GPU lanes unavailable (the trial runs remotely, so this is not fatal)"
fi
[ -f /proc/driver/nvidia/version ] && pass "nvidia kernel module loaded"

section "ffmpeg — the loudness and assembly measurements"
if command -v ffmpeg >/dev/null 2>&1; then
  pass "ffmpeg $(ffmpeg -version 2>/dev/null | head -1 | awk '{print $3}')"
  missing=""
  for flt in ebur128 loudnorm sidechaincompress; do
    ffmpeg -hide_banner -filters 2>/dev/null | grep -q " $flt " || missing="$missing $flt"
  done
  [ -z "$missing" ] && pass "filters: ebur128, loudnorm, sidechaincompress" \
    || fail "ffmpeg is missing filters:$missing"
  command -v ffprobe >/dev/null 2>&1 && pass "ffprobe present" || fail "ffprobe missing"
else
  fail "ffmpeg missing"
fi

section "repo .venv — the graders for P3 and P5"
PY="$REPO/.venv/bin/python"
if [ -x "$PY" ]; then
  out="$("$PY" - <<'EOF' 2>/dev/null
import sys
bad=[]
for m in ("numpy","PIL","google.genai","insightface"):
    try: __import__(m)
    except Exception as e: bad.append(f"{m}: {e}")
try:
    import onnxruntime as ort
    prov=",".join(ort.get_available_providers())
except Exception as e:
    prov="FAIL "+str(e); bad.append(prov)
print("py", sys.version.split()[0], "| onnxruntime providers:", prov)
print("BAD:", "; ".join(bad) if bad else "")
EOF
)"
  echo "$out" | sed -n '1p' | grep -q "py" && pass "$(echo "$out" | sed -n '1p')" || warn "venv python did not report"
  echo "$out" | grep -q "^BAD: $" && pass "numpy, Pillow, google.genai, insightface all import" \
    || fail "$(echo "$out" | grep '^BAD:')"
  echo "$out" | grep -q "CPUExecutionProvider" \
    && [ "$(echo "$out" | grep -o 'ExecutionProvider' | wc -l)" -eq 1 ] \
    && warn "onnxruntime is CPU-only — face re-ID for P3 will be CPU-bound (fine for 3 beats)"
else
  fail "no $PY — run ./install.sh in $REPO"
fi

section "ASR — aiv-verify and the gain table depend on it"
if command -v asr >/dev/null 2>&1; then
  pass "asr present at $(command -v asr)"
  asr --help 2>&1 | grep -q -- "--device" && pass "asr accepts --device" || warn "asr --device flag not advertised"
else
  fail "asr missing — aiv-verify and aiv-levels cannot run"
fi

section "local generation fallback (optional)"
if [ -x "$HOME/.venvs/video/bin/python" ]; then
  t="$("$HOME/.venvs/video/bin/python" -c 'import torch;print(torch.__version__, torch.cuda.is_available())' 2>/dev/null)"
  echo "$t" | grep -q "True" && pass "torch $t" || warn "torch present but CUDA unavailable: $t"
else
  warn "no ~/.venvs/video — aiv-local fallback unavailable (not needed for the trial)"
fi

section "repo CLI"
if [ -d "$DATA" ]; then
  # Deliberately uses AIV_DIR: until 2026-11-26 aiv-info ignored it and silently
  # reported "generic tools only", so this line also guards that regression.
  info="$(AIV_DIR="$DATA" "$REPO/bin/aiv-info" 2>&1 | grep -E '^(profile|data dir)' | tr -s ' ' | tr '\n' ' ')"
  if printf '%s' "$info" | grep -q "profile"; then
    pass "aiv-info via AIV_DIR: $info"
  else
    fail "aiv-info did not resolve the lane from AIV_DIR (got: ${info:-nothing})"
  fi
else
  warn "no data folder at $DATA (set AIV_SCENE)"
fi

section "publishing tool"
if command -v yt-upload >/dev/null 2>&1; then
  pass "yt-upload $(yt-upload --version 2>/dev/null | head -1 | awk '{print $2}')"
else
  warn "yt-upload missing — publishing is outside the trial, but the docs reference it"
fi

section "verification scripts do not swallow failures"
# `|| true` on a verification step turns a broken clip into a clean report. It was
# fixed in scene/grid/verify.sh and film/verify.sh on 2026-11-26; this keeps it out.
bad=""
for v in scene/grid/verify.sh scene/timeline/verify.sh film/verify.sh; do
  [ -f "$REPO/$v" ] || continue
  hits="$(grep -cE '^[^#]*\|\|[[:space:]]*true' "$REPO/$v" 2>/dev/null || true)"
  [ "${hits:-0}" -eq 0 ] || bad="$bad $v($hits)"
done
if [ -z "$bad" ]; then
  pass "no '|| true' on a verification step"
else
  fail "swallowed failures in:$bad"
fi

# A verifier without `set -e` cannot fail: its exit code is that of its last command.
# scene/timeline/verify.sh ran `set -uo pipefail` until 2026-11-26, so a broken decode
# or a silent ebur128 was invisible and only the final ASR pass mattered.
nostrict=""
for v in scene/grid/verify.sh scene/timeline/verify.sh film/verify.sh; do
  [ -f "$REPO/$v" ] || continue
  grep -qE '^set -euo? pipefail' "$REPO/$v" || nostrict="$nostrict $v"
done
if [ -z "$nostrict" ]; then
  pass "every verifier runs under set -e"
else
  fail "verifier missing set -e (cannot fail):$nostrict"
fi
if grep -q "diagnostics" "$REPO/scene/grid/verify.sh" 2>/dev/null; then
  pass "decode check requires empty diagnostics (ffmpeg exits 0 on damaged media)"
else
  warn "decode check may rely on the exit code alone — ffmpeg returns 0 on damaged media"
fi

section "headroom"
avail="$(df -k "$HOME" | awk 'NR==2{print int($4/1048576)}')"
[ "${avail:-0}" -ge 20 ] && pass "disk: ${avail} GB free under \$HOME" || fail "disk: only ${avail} GB free"
ram="$(free -g | awk '/Mem:/{print $7}')"
[ "${ram:-0}" -ge 2 ] && pass "memory: ${ram} GB available" || warn "memory: ${ram} GB available"

if [ "$DEEP" = "1" ]; then
  section "deep: aiv-verify end-to-end (scratch copy, reference data untouched)"
  if [ -d "$DATA" ]; then
    scratch="$(mktemp -d)"
    cp -a "$DATA" "$scratch/scene" 2>/dev/null
    if AIV_DIR="$scratch/scene" timeout 900 "$REPO/bin/aiv-verify" >"$scratch/verify.out" 2>&1; then
      n_sheets="$(ls "$scratch"/scene/samples/frames/*.jpg 2>/dev/null | wc -l)"
      n_asr="$(grep -l 'lp=' "$scratch"/scene/logs/asr-*.txt 2>/dev/null | wc -l)"
      pass "aiv-verify exit 0 — $n_sheets frame sheets, $n_asr ASR transcripts"
      [ "$n_asr" -gt 0 ] && pass "ASR produced real text on $(grep -ho '\[[a-z0-9/]*\]' "$scratch"/scene/logs/asr-*.txt 2>/dev/null | head -1)" \
        || fail "ASR wrote no transcripts — and verify.sh should have failed the run itself"
    else
      fail "aiv-verify failed — see $scratch/verify.out"
    fi
    printf '  log kept at %s\n' "$scratch"
  else
    warn "deep run skipped: no data folder at $DATA"
  fi
fi

printf '\n%d fail(s), %d warn(s)\n' "$fails" "$warns"
[ "$fails" -eq 0 ] || exit 1
