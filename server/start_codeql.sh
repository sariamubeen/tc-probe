#!/usr/bin/env bash
# Start workload C on a Linux host in tmux session tcp-c. Resumable: re-running continues.
# Usage: bash server/start_codeql.sh [hours=24] [host=server] [end=back] [workers=1] [threads=3] [ram=2500]
# The probe is first in line for the OOM killer, and OOMPolicy=continue means an OOM kill of one
# CodeQL process does not stop the scope. C_FINISHED is written only on a clean exit.
set -euo pipefail
cd "$(dirname "$0")/.."
source server/env.sh
HOURS=${1:-24}; HOST=${2:-server}; END=${3:-back}; WORKERS=${4:-1}; THREADS=${5:-3}; RAM=${6:-2500}
MEM=$(( RAM + 1000 ))M  # the JS extractor uses memory outside --ram
.venv/bin/python tcprobe.py setup --artifact >/dev/null
.venv/bin/python tcprobe.py fixture || { echo "fixture gate failed, C not started"; exit 1; }
[ -f results/deadline_c ] && [ "$(cat results/deadline_c)" -gt "$(date +%s)" ] || echo $(( $(date +%s) + HOURS * 3600 )) > results/deadline_c
DEADLINE=$(cat results/deadline_c)
tmux new-session -d -s tcp-c "bash -c 'cd $PWD && source server/env.sh && echo 1000 > /proc/self/oom_score_adj && \
  systemd-run --scope --quiet -p MemoryMax=$MEM -p OOMPolicy=continue nice -n 10 .venv/bin/python tcprobe.py codeql \
  --host $HOST --end $END --workers $WORKERS --threads $THREADS --ram $RAM --deadline $DEADLINE \
  >> results/codeql_$HOST.log 2>&1 && echo C_FINISHED >> results/codeql_$HOST.log || echo C_EXITED_NONZERO >> results/codeql_$HOST.log'"
echo "started tcp-c ($HOST, $END end) until $(date -d @"$DEADLINE")"
