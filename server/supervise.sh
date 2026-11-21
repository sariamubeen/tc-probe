#!/usr/bin/env bash
# Run in its own tmux session next to start_codeql.sh. Every 10 min: keep probe processes
# first in line for the OOM killer, rebuild summary.md, and restart C if its session died
# before the deadline. Usage: bash server/supervise.sh [host=server] [end=back]
cd "$(dirname "$0")/.."
source server/env.sh
HOST=${1:-server}; END=${2:-back}
echo 1000 > /proc/self/oom_score_adj
while true; do
  for p in $(pgrep -f "tcprobe.py|harness/") $(pgrep -f "codeql"); do echo 1000 > /proc/$p/oom_score_adj 2>/dev/null; done
  .venv/bin/python tcprobe.py report >/dev/null 2>&1
  DL=$(cat results/deadline_c 2>/dev/null || echo 0)
  if [ "$(date +%s)" -lt "$DL" ] && ! tmux has-session -t tcp-c 2>/dev/null && ! grep -q C_FINISHED "results/codeql_$HOST.log" 2>/dev/null; then
    echo "$(date) restarting C" >> results/supervise.log
    H=$(( (DL - $(date +%s)) / 3600 + 1 ))
    bash server/start_codeql.sh "$H" "$HOST" "$END" >> results/supervise.log 2>&1
  fi
  [ "$(date +%s)" -gt $((DL + 3600)) ] && break
  sleep 600
done
