#!/usr/bin/env bash
# Progress at a glance: ssh user@host 'bash tc-probe/server/status.sh'
cd "$(dirname "$0")/.."
echo "== sessions"; tmux ls 2>/dev/null || echo none
.venv/bin/python tcprobe.py status
for f in results/codeql_*.log results/sweep.log; do [ -f "$f" ] && { echo "== $f"; tail -2 "$f"; }; done
echo "== resources"; free -m | sed -n 2p; df -h . | tail -1
