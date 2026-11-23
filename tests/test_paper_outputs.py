"""The paper's tables are committed in paper/out/; they must equal what the shipped results produce."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_build_tables():
    spec = importlib.util.spec_from_file_location("build_tables", ROOT / "paper" / "build_tables.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_committed_tables_match_results():
    bt = load_build_tables()
    j, m = bt.render(bt.build(ROOT / "results"))
    assert (ROOT / "paper" / "out" / "tables.json").read_text(encoding="utf-8") == j, \
        "paper/out/tables.json is stale: run python paper/build_tables.py"
    assert (ROOT / "paper" / "out" / "tables.md").read_text(encoding="utf-8") == m


def test_every_figure_is_committed():
    out = ROOT / "paper" / "out"
    for name in ("fig_boundaries", "fig_sweep", "fig_replication", "fig_rates_ecdf"):
        for ext in ("pdf", "png"):
            assert (out / f"{name}.{ext}").stat().st_size > 1000, f"{name}.{ext} missing"
