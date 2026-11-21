#!/usr/bin/env bash
# Copy the code (not results, deps or tools) to ~/tc-probe on a server.
# Usage: TCP_SSH=user@host [TCP_KEY=~/.ssh/key] bash server/push.sh
set -euo pipefail
: "${TCP_SSH:?set TCP_SSH=user@host}"
cd "$(dirname "$0")/.."
KEY=(); [ -n "${TCP_KEY:-}" ] && KEY=(-i "$TCP_KEY")
tar --exclude=node_modules --exclude=dist --exclude=.venv --exclude=__pycache__ --exclude=.mypy_cache \
    --exclude=.pytest_cache --exclude=results --exclude=work --exclude=tools --exclude=.git -czf "${TMPDIR:-/tmp}/tcp.tgz" .
scp -q "${KEY[@]}" "${TMPDIR:-/tmp}/tcp.tgz" "$TCP_SSH":tcp.tgz
ssh "${KEY[@]}" -o BatchMode=yes "$TCP_SSH" 'mkdir -p tc-probe && tar -xzf tcp.tgz -C tc-probe && rm tcp.tgz && echo PUSHED'
