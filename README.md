# tc-probe

tc-probe measures which defenses stop type confusion attacks in TypeScript and Python, and how often real projects check
their parameters at all. It was built for a seminar paper on type confusion in gradually typed languages (CISPA Web
Security Seminar, WiSe 2026/27). It starts from Troppmann, Fass and Staicu, "Typed and Confused" (ASE 2024).

## Workloads

| | What it does | Output |
|---|---|---|
| A | Core matrix: the paper's attacks (R1 to R5) against 31 defense cells at pinned versions | `results/matrix.jsonl` |
| B | Version sweep: every immer release and the releases of NestJS, TypeScript, typescript-eslint, zod, class-validator, pydantic, beartype, typeguard, FastAPI and mypy (871 installs) | `results/sweep.jsonl` |
| C | CodeQL re-measurement of the paper's TypeScript check rates, with two extensions that also count schema validators and validated entry points | `results/codeql*.jsonl` |

`python tcprobe.py report` writes `results/summary.md`. `python tcprobe.py dashboard` writes a self-contained `results/dashboard.html`
(no network requests, light and dark mode, a table view under every chart).

## What the probe found

- Annotations alone stop nothing. `tsc --strict` and `mypy --strict` pass the `["admin"]` payload in every version tested
  (TypeScript 3.0 to 7.0, mypy 0.800 to 2.4.1). Typing `JSON.parse` as `unknown` (ts-reset, from TypeScript 3.2),
  typescript-eslint's `no-unsafe-*` rules (4.0 to 8.73) and `mypy --disallow-any-expr` all reject it statically.
- NestJS: a primitive `@Body("appType") appType: string` crashes with HTTP 500 in every version from 5.0 to 12.6, with and
  without `ValidationPipe`, including `transform: true`. A DTO with `@IsString()` rejects it. For `@Query`, `transform: true`
  coerces arrays to strings from 10.4.12 on (the version that added `String(value)` for `String` metatypes).
- immer: the CVE-2020-28477 string-path PoC pollutes `Object.prototype` in 7.0.0 to 8.0.0. The CVE-2021-23436 array-path
  bypass of that fix works up to 9.0.5 and is fixed in 9.0.6.
- Python: pydantic `validate_call` (from 1.5.1), beartype, typeguard and FastAPI (from 0.9.1; older releases no longer
  install) reject the payloads at runtime.

- CodeQL, 3,555 of the artifact's 9,935 TypeScript repos (a 36% random sample): counting schema validator calls and
  validated NestJS entry points as checks moves the paper's rates by at most 0.03 points. Annotated parameters go from
  1.88% to 1.91%, annotated primitive parameters from 0.58% to 0.59%. Only 289 repos call a listed validator at all.
- 922 primitive-annotated NestJS `@Body/@Query/@Param` parameters in 50 repos have no type check in the handler, and
  19 of those repos install no `ValidationPipe`: the Listing 4 pattern is common.
- The unchanged artifact query on dated checkouts gives the artifact's exact `par_total` for 1,956 repos and is within
  15% for 2,919. Full tables are in `results/summary.md`; `python tcprobe.py dashboard` draws them.

## Results used in the paper

The paper cites release `v1.0.0`. Every probe table and figure in it is rebuilt from `results/` by the scripts in
`paper/`. Their output is committed in `paper/out/`, and a unit test fails if it falls out of date.

| In the paper | Data | Built by |
|---|---|---|
| Table: type-check rates re-measured | `results/codeql_merged.jsonl` | `paper/build_tables.py` |
| Table: countermeasure matrix | `results/matrix.jsonl` | `paper/build_tables.py` |
| Appendix table: version sweep | `results/sweep.jsonl` | `paper/build_tables.py` |
| Appendix table: scope of the re-measurement | `results/codeql_merged.jsonl`, `results/codeql_merge_report.json` | `paper/build_tables.py` |
| Figure: boundary model | the matrix cells named in it | `paper/build_figures.py` |
| Figure: version sweep | `results/sweep.jsonl` | `paper/build_figures.py` |
| Figure: replication of `par_total` | `results/codeql_merged.jsonl` | `paper/build_figures.py` |
| Figure: per-repo check rates | `results/codeql_merged.jsonl` | `paper/build_figures.py` |

```sh
git clone --branch v1.0.0 https://github.com/sariamubeen/tc-probe.git && cd tc-probe
python paper/build_tables.py                                                                # standard library only
uv run --no-project --with-requirements paper/requirements.txt python paper/build_figures.py  # matplotlib, pinned
```

What every results file holds is in [results/README.md](results/README.md).

## Quick start

Requirements: Python 3.10 or newer for the CLI, git, Node 22 LTS, and bun or npm. B also needs uv.

```sh
git clone https://github.com/sariamubeen/tc-probe.git && cd tc-probe
python tcprobe.py doctor          # what is installed, which workloads can run
python tcprobe.py setup           # case dependencies and the Python venv (A, B)
python tcprobe.py matrix          # A, a few minutes
python tcprobe.py sweep           # B, several hours; resumable
python tcprobe.py report          # results/summary.md
python tcprobe.py dashboard       # results/dashboard.html
```

For C:

```sh
python tcprobe.py setup --codeql --artifact    # CodeQL 2.16.2 bundle and the Zenodo artifact (md5 checked)
python tcprobe.py fixture                      # gate: our queries on hand-counted fixtures
python tcprobe.py codeql --host laptop --end front --workers 3 --threads 4 --ram 3500 --deadline <epoch>
```

`./tcprobe` (Linux, macOS) and `tcprobe.cmd` (Windows) are shortcuts for `python tcprobe.py`. Each subcommand wraps one
script in `harness/`, and `python tcprobe.py <command> --help` lists its options.

| Command | Does |
|---|---|
| `doctor` | checks tools and versions, says which workloads are ready |
| `setup [--ts] [--py] [--codeql] [--artifact] [--all]` | installs what a workload needs; tools already on PATH are used |
| `matrix`, `sweep`, `codeql` | run workloads A, B, C; every job is appended to a JSONL file and skipped on restart |
| `fixture` | runs both CodeQL extensions on `codeql/fixture*/` and compares with `expected.json` |
| `pull --ssh user@host` | copies a remote host's C records and heartbeat into `results/` |
| `merge` | merges C records of all hosts, checks host equivalence and gaps, writes the Linux retry list |
| `report`, `dashboard [--serve]` | summary.md, dashboard.html, or a live dashboard on `127.0.0.1:8765` |
| `status` | heartbeat of each running workload |
| `scrub` | removes home and checkout paths from `results/*.jsonl` before you share them |
| `test` | unit tests |

Running C on several machines, and the server scripts, are described in [docs/workload-c.md](docs/workload-c.md).
How cells are classified and what each query counts is in [docs/method.md](docs/method.md).

## Platforms

| | Linux | Windows |
|---|---|---|
| A | run in full (Node 22.23.5, Python 3.12) | run in full (Node 26.8.1, Python 3.12); all 31 outcomes identical to Linux |
| B | run in full | not tested |
| C | run in full | run in full; 280 of 284 repos analysed on both give identical values (see docs/method.md) |
| report, dashboard, tests | yes | yes |

## Pinned versions (A)

TypeScript 6.0.3, typescript-eslint 8.73.0, eslint 10.15.0, @total-typescript/ts-reset 0.6.1, zod 4.6.7, immer 11.2.10 and
8.0.1, NestJS 12.6.0, class-validator 0.15.1, class-transformer 0.5.1, rxjs 7.8.2, reflect-metadata 0.2.2, mypy 2.4.1,
pyright 1.1.414, pydantic 2.14.4, beartype 0.23.1, typeguard 4.6.1, FastAPI 0.165.0. `cases/ts/bun.lock` pins the rest.
Each run records its exact versions in the first line of `results/matrix.jsonl`.

## Layout

```
tcprobe.py        CLI
harness/          runners (matrix, sweep, codeql_run), merge, report, dashboard, setup
cases/ts, cases/py  attack cases R1 to R5 and their static-analysis inputs
codeql/           our two queries, the shared validator library, fixtures with expected counts
server/           Linux scripts: setup without root, tmux runs with OOM protection, status
windows/          restart loop for a long C run under Task Scheduler
tests/            unit tests for classification, merging, ordering, rendering and the paper outputs
results/          the records behind the paper (results/README.md describes each file)
paper/            scripts that rebuild the paper's probe tables and figures; output in paper/out/
```

## License

GPL-3.0, see `LICENSE`. Our CodeQL queries import `TA_model.qll` from the "Typed and Confused" artifact (Zenodo record
13760256, GPL-3.0). `setup --artifact` downloads that artifact; it is not part of this repository. The CodeQL CLI is
downloaded from GitHub under its own license, which permits use on open-source codebases and for academic research; read
it before any other use.
