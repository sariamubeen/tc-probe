# Source this to put the probe's private tools first on PATH.
_TCP_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PATH="$_TCP_ROOT/tools/node/bin:$_TCP_ROOT/tools/bun/bin:$_TCP_ROOT/tools/uv:$_TCP_ROOT/tools/codeql:$PATH"
export UV_CACHE_DIR="$_TCP_ROOT/tools/cache/uv"
export BUN_INSTALL_CACHE_DIR="$_TCP_ROOT/tools/cache/bun"
export npm_config_cache="$_TCP_ROOT/tools/cache/npm"
export UV_PYTHON_INSTALL_DIR="$_TCP_ROOT/tools/python"
