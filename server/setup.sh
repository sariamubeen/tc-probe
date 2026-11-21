#!/usr/bin/env bash
# One-time setup on a Linux server without root: Node, bun, uv and Python go under tc-probe/tools;
# nothing system-wide is changed. Safe to re-run. --with-c also installs CodeQL and the artifact.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
T="$ROOT/tools"
mkdir -p "$T"
NODE_VERSION="v22.23.5"
PY_VERSION="3.12"

if [ ! -x "$T/node/bin/node" ]; then
  curl -fsSL "https://nodejs.org/dist/$NODE_VERSION/node-$NODE_VERSION-linux-x64.tar.xz" -o "$T/node.tar.xz"
  mkdir -p "$T/node" && tar -xJf "$T/node.tar.xz" -C "$T/node" --strip-components=1 && rm "$T/node.tar.xz"
fi
if [ ! -x "$T/bun/bin/bun" ]; then
  curl -fsSL https://bun.sh/install | BUN_INSTALL="$T/bun" bash >/dev/null
fi
if [ ! -x "$T/uv/uv" ]; then
  curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="$T/uv" UV_NO_MODIFY_PATH=1 sh >/dev/null
fi

source "$ROOT/server/env.sh"

cd "$ROOT/cases/ts"
bun install --frozen-lockfile 2>/dev/null || bun install
node node_modules/typescript/bin/tsc -p tsconfig.build.json

cd "$ROOT"
[ -x .venv/bin/python ] || uv venv .venv --python "$PY_VERSION"
uv pip install --python .venv/bin/python -r requirements.txt
npx --yes pyright@1.1.414 --version >/dev/null
echo "SETUP_OK node=$(node --version) bun=$(bun --version) uv=$(uv --version | cut -d' ' -f2) py=$(.venv/bin/python --version)"
if [ "${1:-}" = "--with-c" ]; then
  .venv/bin/python tcprobe.py setup --codeql --artifact   # CodeQL 2.16.2 into tools/codeql, Zenodo artifact into work/
  .venv/bin/python tcprobe.py fixture
fi
