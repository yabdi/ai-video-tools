#!/usr/bin/env bash
# Local watcher: wait for both LoRAs on the pod, sample them, pull everything back.
# Run detached; prints progress lines so a job log shows where it is.
set -uo pipefail

POD=root@77.93.143.79
PORT=10273
SSH="ssh -i $HOME/.ssh/runpod_wan -p $PORT -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o BatchMode=yes -o ConnectTimeout=10"
LOCAL="$HOME/my-ai-video/adult"

say() { echo "[$(date -u +%H:%M:%S)] $*"; }

say "waiting for sal_lora_low + mina_lora_low ..."
for i in $(seq 1 400); do          # ~3.3 h ceiling
  # numeric guards: a multi-line or empty remote reply used to break `[ -eq ]`
  have=$($SSH $POD 'ls /workspace/out/*.safetensors 2>/dev/null | wc -l' 2>/dev/null | tr -dc '0-9' | head -c 3)
  busy=$($SSH $POD 'pgrep -fc wan_train_network || true' 2>/dev/null | tr -dc '0-9' | head -c 3)
  : "${have:=0}"; : "${busy:=0}"
  case "$have" in ''|*[!0-9]*) have=0 ;; esac
  case "$busy" in ''|*[!0-9]*) busy=1 ;; esac
  [ "$have" -ge 2 ] && [ "$busy" -eq 0 ] && { say "both LoRAs present, trainer idle"; break; }
  if [ $((i % 10)) -eq 0 ]; then
    say "  still working: safetensors=$have trainers=$busy"
    $SSH $POD 'tail -c 120 /workspace/logs/train-low.log | tr "\r" "\n" | tail -1' 2>/dev/null
  fi
  sleep 30
done

if [ "$have" -lt 2 ]; then say "ABORT: only $have LoRA(s) after wait"; exit 1; fi

for who in sal mina; do
  say "sampling $who"
  $SSH $POD "bash /workspace/train/eval.sh $who" 2>&1 | tail -20
done

say "pulling LoRAs and samples"
mkdir -p "$LOCAL/lora" "$LOCAL/samples"
rsync -az -e "$SSH" "$POD:/workspace/out/*.safetensors" "$LOCAL/lora/" 2>&1 | tail -2
rsync -az -e "$SSH" "$POD:/workspace/samples/" "$LOCAL/samples/" 2>&1 | tail -2
say "DONE: $(ls -1 "$LOCAL/lora" 2>/dev/null | tr '\n' ' ')"
# terminate: this pod has NO volume disk, so a stop wipes /workspace anyway
say "terminating pod (container disk is ephemeral here)"
curl -s -m 30 -X POST -H "Authorization: Bearer $(cat $HOME/.config/runpod/token)" \
  -H "Content-Type: application/json" -d '{"action":"terminate"}' \
  https://api.runpod.io/v2/pods/cic10b00ig4p0r/action -o /dev/null -w 'terminate http=%{http_code}\n' || true
