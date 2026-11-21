#!/usr/bin/env bash
# Start workloads A and B in a tmux session. C is started separately by start_codeql.sh
# after its fixture gate. Re-running resumes: finished sweep jobs are skipped.
set -euo pipefail
cd "$(dirname "$0")/.."
source server/env.sh
echo 1000 > /proc/self/oom_score_adj  # if memory runs out, the kernel kills the probe, not production services
DEADLINE=$(( $(date +%s) + 41400 ))   # 11.5 h
echo "$DEADLINE" > results/deadline
tmux new-session -d -s tcp-ab "bash -lc 'cd $PWD && source server/env.sh && \
  systemd-run --scope --quiet -p MemoryMax=1500M nice -n 10 .venv/bin/python harness/matrix.py > results/matrix.log 2>&1; \
  systemd-run --scope --quiet -p MemoryMax=1500M nice -n 10 .venv/bin/python harness/sweep.py --workers 2 --deadline $DEADLINE >> results/sweep.log 2>&1; \
  echo AB_FINISHED >> results/sweep.log'"
echo "started tcp-ab, deadline $(date -d @$DEADLINE)"
