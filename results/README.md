# results/

The records behind the paper. Every file is written by a workload and read by `harness/dataset.py`, the one loader
that `report`, `dashboard` and `paper/build_*.py` share. Paths are scrubbed (`python tcprobe.py scrub`); run-time state
(logs, heartbeats, attempt counters) is not shipped.

| File | Workload | What it holds | Used in the paper |
|---|---|---|---|
| `matrix.jsonl` | A | First line: `kind: env` with every pinned version. Then one record per cell, 31 in all. | countermeasure matrix table |
| `matrix.md` | A | The same cells as a table, written by `matrix`. | |
| `sweep.jsonl` | B | One record per install, 871 in all. | version sweep figure and appendix table |
| `sweep_versions.json` | B | The release list the sweep drew from, per package. | |
| `codeql_sample.json` | C | The first 300-repo sample (seed 20261121, cutoff 2024-06-03). | |
| `codeql_order.json` | C | The full randomized order of the artifact's 9,935 eligible TypeScript repos. Batch 1 is the 300-repo sample (seed 20261121); the rest are shuffled with seed 20261122. Hosts work through this order from opposite ends. | scope appendix table (n eligible) |
| `codeql.jsonl` | C | The first night run: 300 repos, schema 1 (paper and validator queries, no entry query), host `server-night`. The merge prefers schema 2 records of the same repo. | via the merge |
| `codeql_v2_laptop.jsonl`, `codeql_v2_server.jsonl` | C | Schema 2 records from the two hosts: 2,389 and 1,296. | via the merge |
| `codeql_v2_server-retry.jsonl` | C | 6 repos that failed to check out on Windows, rerun on Linux. | via the merge |
| `codeql_merged.jsonl` | C | One record per repo after the merge: 3,685 attempted, 3,555 ok. | rates table, replication and check-rate figures, scope appendix table |
| `codeql_merge_report.json` | C | The merge's checks: runs, contiguity of each host's range, host equivalence (Linux vs Windows on repos analysed by both), gaps, the retry list size. | scope appendix table (equivalence) |
| `codeql_gate.json` | C | The fixture gate the runner passed before the run: our queries against hand-counted fixtures. | |
| `retry_on_linux.txt` | C | Repos still waiting for a Linux retry. Empty: none left. | |
| `summary.md` | all | Everything above as tables (`python tcprobe.py report`). | |

## Record fields

**A, `matrix.jsonl`.** Fields per record:

| Field | Meaning |
|---|---|
| `row` | The attack, R1 to R5 |
| `column` | The defense |
| `kind` | `runtime` or `static` |
| `predicted` | The predicted outcome |
| `outcome` | `S` rejected statically, `R` rejected at run time, `C` coerced, `P` attack passes, `X` passes and crashes, `NA` not applicable |
| `consequence` | What the attack did |
| `valid` | Whether both controls behaved as expected |
| `matches_prediction` | Whether `outcome` equals `predicted` |
| `inputs` | The benign, blocked and attack inputs |
| `observed` | What each input produced, including the value and type at the sink |
| `process` | Exit codes and timings |

**B, `sweep.jsonl`.** Fields per record:
- `job` (`package@version`), `family`, `version`, `duration_s`.
- `status`: `ok`, `incompatible` (does not install or import) or `harness_error`.
- `cells`: one entry per cell, each with `outcome`, `valid` and `consequence` (or `reason`).

**C, `codeql*.jsonl`.** Fields per record:

| Field | Meaning |
|---|---|
| `repo`, `sha`, `commit_date` | The repo and its checkout: the last commit before the cutoff |
| `status` | `ok`, or why not: `clone_failed`, `db_failed`, `db_timeout`, `no_commit_before_cutoff`, `query_entry_failed` |
| `t` | Seconds per step |
| `host`, `codeql`, `runner` | Provenance. `runner` is the sha256 prefix of `harness/codeql_run.py`. |
| `paper` | The output of the artifact's query, unchanged (the metrics behind the paper's Table 1), for example `par_total`, `par_ann`, `tc_ann`, `tc_unann`, `par_prim_total`, `par_prim_tc`, `rfs_total`, `rfs_tc`, `trans_total`, `trans_tc` |
| `ext` | The same counts with schema-validator calls also counted as checks (`*_ext`), plus `validator_calls` and `validator_files` |
| `entry` | Schema 2 only. NestJS entry points: `nest_params`, `nest_prim_params`, `nest_prim_tc`, `validation_pipe`, `dto_params`, `dto_params_rules`, and the rates with validated entry points counted (`*_all`) |
| `artifact_row`, `replication` | The artifact's own values for this repo, and ours next to them |

What each query counts, and why, is in [../docs/method.md](../docs/method.md).

## Regenerating the paper's tables and figures

```sh
python paper/build_tables.py                                                                # paper/out/tables.json, tables.md
uv run --no-project --with-requirements paper/requirements.txt python paper/build_figures.py  # paper/out/fig_*.pdf, fig_*.png
```
