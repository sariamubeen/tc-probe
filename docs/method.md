# Method

## Attack rows

- R1 Listing 1 (TS): `{"name":["admin"]}` from `JSON.parse` passes `username !== "admin"`, and `secret[["admin"]]` coerces
  the key to `"admin"`.
- R2 patch path `[["__proto__"], "polluted"]` passes `p === "__proto__"`: a minimal re-implementation, plus real immer
  (CVE-2020-28477 string path, CVE-2021-23436 array path).
- R3 Listing 4: NestJS `@Body("appType") appType: string` reaching `toLocaleLowerCase` (no pipe, `ValidationPipe`,
  `ValidationPipe({transform:true})`, a DTO with `@IsString()`), the same with `@Query`, and FastAPI
  `appType: str = Body(..., embed=True)`.
- R4 Listing 1 in Python (baseline, pydantic `validate_call` or v1 `validate_arguments`, beartype, typeguard).
- R5 path traversal: `name.includes("..")` / `".." in name` with `["../../../../etc/passwd"]`, TS and Python.

Listing 1 types `secret` as `Record<string, string>`, because the paper's literal object type fails `--strict` with TS7053.

## Outcomes and controls

S rejected statically, R rejected at runtime, C coerced to the declared type, P passed through (the attack works),
X passed through and crashed (unhandled error, HTTP 500), NA the feature or API does not exist in that version.

Every runtime cell runs three inputs: a benign `ok` control, a `blocked` control the application's own check must stop, and
the attack. The cases record `typeof` and the value at each sink, which separates C from P without guessing. A cell is valid
only if both controls behave; otherwise it is INVALID, a harness problem and never a finding. Static cells need a positive
control (an ill-typed call flagged with the expected code on a `@boundary` line) and a negative control (a clean file).
`harness/classify.py` holds the rules and `tests/test_classify.py` covers each branch.

Predictions in `harness/matrix.py` were written after a manual smoke run of the cases, not before it. One cell differs
from its prediction: Nest `ValidationPipe({transform:true})` on a `@Body` string was predicted C and gives X.

## B: version sweep

Each version installs into a fresh directory from the shared bun and uv caches. Era adapters keep old versions comparable
instead of failing: `enablePatches()` for immer 6+, legacy eslint config before eslint 9, the matching rxjs and
reflect-metadata per Nest major (Nest 5 has no `platform-express` package), `validate_arguments` for pydantic v1, and for
FastAPI `httpx<0.28` and `anyio<4` below 0.88. A Python version that will not install on 3.12 is retried on 3.8. A version
that installs on neither is `inc` (incompatible), which is data and not an error.

## C: CodeQL re-measurement

**Artifact and tool.** Zenodo record 13760256, `typeconfusion_study.zip`, md5 `5fc3a1f2f0d98fd8ebc2a43828acc0ea`. Its
`codeql-custom-queries-javascript` folder is used unchanged; `setup --artifact` copies it to `codeql/artifact-queries/`
and adds our files. CodeQL CLI 2.16.2, the version the artifact README names.

**Population and order.** The artifact's own TS filter (top 10,000 repos by stars, size below 3e6), restricted to repos with a
row in `results/typescript_03_06_24.csv`: 9,935 repos. Batch 1 is a seed-20261121 sample of 300 (the first run); the
remaining repos follow, shuffled with seed 20261122. Every host derives this order on its own. One host works from the
front, another from the back, so together they cover a prefix and a suffix of one random permutation, which is itself a
uniform random sample. At the deadline no host claims a new repo; repos in flight finish, so each host's set stays
contiguous. `merge` reports any gap.

**Commit.** Each repo is checked out at its last commit before 2024-06-03, the artifact's TS analysis date, so the unchanged
query doubles as a replication check against the artifact's per-repo CSV row.

**Queries.** Three per repo, each a lower bound on what is checked:

- `paper`: the artifact's `type_annotations_js.ql`, unchanged.
- `ext`: a parameter also counts as checked if it, or a property read of it, flows by local data flow into an argument of
  zod `parse/safeParse/parseAsync/safeParseAsync`, ajv `validate` or a compiled ajv validator, joi
  `validate/validateAsync/attempt/assert`, yup `validate/validateSync/isValid/isValidSync`, superstruct
  `assert/is/create/validate`, io-ts `decode/is`, or typia `assert/is/validate/assertEquals/equals/validateEquals`, in a
  file that imports that module.
- `entry`: adds (E1) Nest `@Body/@Query/@Param` parameters typed by a project class with class-validator decorators, in a
  project that creates a `ValidationPipe` or uses `UsePipes`, and (E2) parameters that receive, through some call, the
  result of a validator call or a property read of it up to two levels deep. It also counts primitive-annotated Nest
  parameters (the Listing 4 pattern), which `ValidationPipe` never validates.

The definitions in the query headers were fixed before the queries ran on real repositories. `codeql/fixture/` and
`codeql/fixture_entry/` hold hand-written projects whose expected counts are in `expected.json`; `tcprobe.py fixture` must
match them exactly before a C run starts.

**Replication.** Over the first 286 repos, the unchanged query gives the artifact's exact `par_total` for 154 and is within
15% for 232; the median relative difference is 0 for every compared metric. The artifact cloned each repo's HEAD in 2024,
while this run uses a dated checkout, so exact agreement is not expected for repos with many commits around the cutoff.

**Differences from the artifact pipeline.** 2 to 4 CodeQL threads and `--ram` 2000 to 3000 instead of 12 threads, a query
timeout of 900 s instead of 120 s, and a blobless clone with a dated checkout instead of cloning HEAD.

**Host equivalence.** Repos analysed by two hosts at the same commit must give identical `paper` and `ext` values. The
first Windows pilot found two differences: on Linux the JavaScript extractor skips every dot-directory except `.github`,
while on Windows it decides by the hidden attribute and extracted `.yarn/releases/*.cjs` and `.circleci/*.yml`. The
runner now marks dot-directories hidden on Windows before extraction (`hide_dot_dirs` in `harness/codeql_run.py`); with
that, 280 of the 284 repos analysed on both Linux and Windows give identical values. Two differ in `file_total` only,
which `merge` reports separately, since YAML files carry no functions or parameters. Four differ in `trans_total` only:
with the same files, functions and parameters, Windows finds fewer transition functions (pmndrs/maath 6 vs 13,
solid-primitives 132 vs 137, hookstate 18 vs 20, volar 84 vs 92). The cause is not known yet, so Windows values of
`trans_total` and `trans_tc` should be read as a lower bound. Repos that fail to check out on Windows (path length or reserved names) go to
`results/retry_on_linux.txt`.

**Run.** The laptop (Windows) worked from the front and the server (Linux) from the back, from 2026-11-21 11:08 to
2026-11-22 15:45 CET, then both were stopped by hand. The laptop was idle for about 7 hours in between (a closed console
window and a low system-drive guard), so its share is smaller than planned. Result: 3,685 repos attempted, 3,555 ok;
the 6 repos that failed to check out on Windows were rerun on Linux (5 ok). Repos in flight at the stop were not recorded;
one of them falls inside the laptop's range [0, 2389].

**Record.** Each line of `results/codeql_v2_<host>.jsonl` holds the repo, its order index and batch, the commit and its
date, per-step timings, the three query results, the artifact's CSV row, and provenance: host, end, CodeQL version,
sha256 of each query, library and the runner, threads, RAM and workers.
