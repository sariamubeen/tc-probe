# tc-probe results

Generated 2026-11-21T18:25:37+05:00 from `results/`.

Run state:

- heartbeat_codeql.json: 247 finished, None remaining, None/h (at 2026-11-21T06:21:18, host clock)
- heartbeat_sweep.json: ['finished'] (at 2026-11-21T00:53:10, host clock)

## A. Core matrix (pinned versions)

Node v22.23.5, Python 3.12.16. Outcomes: S static reject, R runtime reject, C coerced, P passed (attack works), X passed and crashed, NA feature absent. (!) = differs from prediction.

| Row | Defense | Kind | Outcome | Predicted | Consequence |
|---|---|---|---|---|---|
| R1 Listing 1 (TS) | none | runtime | **P** | P | validation bypassed, secret disclosed |
| R1 Listing 1 (TS) | zod 4 | runtime | **R** | R | rejected: Error |
| R2 __proto__ path (TS) | none (Listing 2 check) | runtime | **P** | P | Object.prototype polluted |
| R2 __proto__ path (TS) | zod 4 | runtime | **R** | R | rejected: [ { "expected": "string", "code": "invalid_type", "path": [ "patches", 0, "path" |
| R2 __proto__ path (TS) | immer 8.0.1 (real) | runtime | **P** | P | Object.prototype polluted |
| R2 __proto__ path (TS) | immer current (real) | runtime | **R** | R | rejected: [Immer] Patching reserved attributes like __proto__, prototype and constructor i |
| R3 Listing 4 NestJS (TS) | no pipe | runtime | **X** | X | unhandled TypeError, HTTP 500 |
| R3 Listing 4 NestJS (TS) | ValidationPipe default | runtime | **X** | X | unhandled TypeError, HTTP 500 |
| R3 Listing 4 NestJS (TS) | ValidationPipe transform:true | runtime | **X** (!) | C | unhandled TypeError, HTTP 500 |
| R3 Listing 4 NestJS (TS) | DTO + @IsString() | runtime | **R** | R | rejected by framework: HTTP 400 |
| R3 Listing 4 NestJS @Query (TS) | no pipe | runtime | **X** | X | unhandled TypeError, HTTP 500 |
| R3 Listing 4 NestJS @Query (TS) | ValidationPipe transform:true | runtime | **C** | C | coerced to 'WebApp,x', HTTP 400 |
| R3 Listing 4 FastAPI (Py) | FastAPI Body(embed) str | runtime | **R** | R | rejected by framework: HTTP 422 |
| R4 Listing 1 (Py) | none | runtime | **X** | X | crash: TypeError: unhashable type: 'list' |
| R4 Listing 1 (Py) | pydantic validate_call | runtime | **R** | R | rejected: ValidationError |
| R4 Listing 1 (Py) | beartype | runtime | **R** | R | rejected: BeartypeCallHintParamViolation |
| R4 Listing 1 (Py) | typeguard | runtime | **R** | R | rejected: TypeCheckError |
| R5 path traversal (TS) | none | runtime | **P** | P | traversal: reached the exact target /etc/passwd |
| R5 path traversal (TS) | zod 4 | runtime | **R** | R | rejected: Error |
| R5 path traversal (Py) | none | runtime | **P** | P | filter bypassed, path escapes the root but is mangled ("/etc/passwd']"): not an arbitrary-file read |
| R5 path traversal (Py) | pydantic validate_call | runtime | **R** | R | rejected: ValidationError |
| R5 path traversal (Py) | beartype | runtime | **R** | R | rejected: BeartypeCallHintParamViolation |
| R5 path traversal (Py) | typeguard | runtime | **R** | R | rejected: TypeCheckError |
| R1 Listing 1 (TS) | tsc --strict | static | **P** | P | no diagnostic at the boundary |
| R1 Listing 1 (TS) | tsc + ts-reset (JSON.parse: unknown) | static | **S** | S | flagged: TS18046 |
| R1 Listing 1 (TS) | typescript-eslint no-unsafe-* | static | **S** | S | flagged: @typescript-eslint/no-unsafe-argument, @typescript-eslint/no-unsafe-assignment, @typescript-eslint/no |
| R3 Listing 4 NestJS (TS) | tsc --strict | static | **P** | P | no diagnostic at the boundary |
| R3 Listing 4 NestJS (TS) | typescript-eslint no-unsafe-* | static | **P** | P | no diagnostic at the boundary |
| R4 Listing 1 (Py) | mypy --strict | static | **P** | P | no diagnostic at the boundary |
| R4 Listing 1 (Py) | mypy --strict --disallow-any-expr | static | **S** | S | flagged: misc |
| R4 Listing 1 (Py) | pyright 1.1.414 strict | static | **P** | P | no diagnostic at the boundary |

31 cells, 0 INVALID, 1 differs from the prediction.

Versions: typescript 6.0.3, eslint 10.15.0, typescript-eslint 8.73.0, @total-typescript/ts-reset 0.6.1, zod 4.6.7, immer 11.2.10, immer-8 8.0.1, @nestjs/common 12.6.0, @nestjs/core 12.6.0, @nestjs/platform-express 12.6.0, class-validator 0.15.1, class-transformer 0.5.1, reflect-metadata 0.2.2, rxjs 7.8.2, mypy 2.4.1, pydantic 2.14.4, pydantic-core 2.50.5, beartype 0.23.1, typeguard 4.6.1, fastapi 0.165.0, starlette 1.10.0

## B. Version sweep

Each version installed fresh. Ranges are contiguous runs of the same outcome in version order. `inc` = could not be installed or imported on Python 3.12 or 3.8 / with the era's peers; `INV` = controls failed.

871 jobs: incompatible 8, ok 863.

### beartype (23 versions, 0.1.1 to 0.23.1)

- `R4`: 0.1.1-0.23.1 **R**
- `R5`: 0.1.1-0.23.1 **R**

### class-validator (7 versions, 0.9.1 to 0.15.1)

- `dto`: 0.9.1-0.15.1 **R**

### fastapi (165 versions, 0.1.19 to 0.165.0)

- `body_str`: 0.1.19-0.8.0 **inc**; 0.9.1-0.165.0 **R**

### immer (166 versions, 1.0.0 to 11.2.10)

- `array_path`: 1.0.0-1.4.0 **NA**; 1.5.0-1.8.0 **R(incidental: attack had no effect (silently ignored))**; 1.8.1 **NA(broken package)**; 1.8.2-1.10.5 **R(incidental: attack had no effect (silently ignored))**; 1.11.0-6.0.9 **R(incidental: immer drafts cannot have computed proper)**; 7.0.0-7.0.12 **P**; 7.0.13 **NA(broken package)**; 7.0.14-9.0.3 **P**; 9.0.4 **NA(broken package)**; 9.0.5 **P**; 9.0.6-11.2.10 **R(reserved-key guard)**
- `string_path`: 1.0.0-1.4.0 **NA**; 1.5.0-1.8.0 **R(incidental: no effect)**; 1.8.1 **NA**; 1.8.2-1.10.5 **R(incidental: no effect)**; 1.11.0-6.0.9 **R(incidental: immer drafts cannot have computed proper)**; 7.0.0-7.0.12 **P**; 7.0.13 **NA**; 7.0.14-8.0.0 **P**; 8.0.1-9.0.3 **R(reserved-key guard)**; 9.0.4 **NA**; 9.0.5-11.2.10 **R(reserved-key guard)**
- `string_path` = CVE-2020-28477 PoC, `array_path` = CVE-2021-23436 PoC. R(incidental) means the PoC did not pollute for an unrelated reason; it does not show the version is safe.

### mypy (47 versions, 0.800 to 2.4.1)

- `any_expr`: 0.800-2.4.1 **S**
- `strict`: 0.800-2.4.1 **P**

### nest (52 versions, 5.0.1 to 12.6.0)

- `dto`: 5.0.1-12.6.0 **R**
- `none`: 5.0.1-12.6.0 **X**
- `vp-default`: 5.0.1-12.6.0 **X**
- `vp-transform`: 5.0.1-12.6.0 **X**

### nest-query (52 versions, 5.0.1 to 12.6.0)

- `query-none`: 5.0.1-12.6.0 **X**
- `query-vp-transform`: 5.0.1-10.3.10 **X**; 10.4.22-12.6.0 **C**

### nest-query-bisect (34 versions, 10.3.0 to 10.4.22)

- `query-vp-transform`: 10.3.0-10.4.11 **X**; 10.4.12-10.4.22 **C**

### pydantic (26 versions, 1.0 to 2.14.4)

- `R4`: 1.0-1.4 **NA**; 1.5.1-2.14.4 **R**
- `R5`: 1.0-1.4 **NA**; 1.5.1-2.14.4 **R**

### ts-eslint (212 versions, 4.0.1 to 8.73.0)

- `eslint_unsafe`: 4.0.1-8.73.0 **S**

### typeguard (22 versions, 2.0.2 to 4.6.1)

- `R4`: 2.0.2-4.6.1 **R**
- `R5`: 2.0.2-4.6.1 **R**

### typescript (32 versions, 3.0.3 to 7.0.2)

- `ts_reset`: 3.0.3-3.1.8 **NA**; 3.2.4-7.0.2 **S**
- `tsc_strict`: 3.0.3-7.0.2 **P**

### zod (33 versions, 3.0.2 to 4.6.7)

- `R1`: 3.0.2-4.6.7 **R**
- `R2`: 3.0.2-4.6.7 **R**
- `R5`: 3.0.2-4.6.7 **R**

### Sweep anomalies

- none

## C. CodeQL re-measurement (artifact query unchanged + validator and entry-point extensions)

CodeQL CLI 2.16.2 bundle (artifact README version). One shared random order of the ? eligible artifact TS repos (batch 1 = seed ? sample of ?, then the rest shuffled with seed ?); each repo at its last commit before ?. For the paper only if Dominic agrees.

Both extensions are lower bounds: `ext` counts a parameter only if it, or a property read of it, flows into a validator call in the same function; `entry` adds Nest parameters typed by a DTO with class-validator rules in a project that installs a ValidationPipe, and values passed on after a validator call.

300 repos attempted: clone_failed 6, db_failed 2, no_commit_before_cutoff 5, ok 286, query_paper_timeout 1.
Replication gate (first 5 ok repos, par_total and par_ann within 15%): **PASSED**.

### Hosts

| Source | Host | End | Records | ok | Order range | Gaps | Median s/repo |
|---|---|---|---|---|---|---|---|
| codeql.jsonl | server-night | None | 300 | 286 | None | 0 | 57 |

Host equivalence: 0/0 repos analysed by two runs at the same commit give identical paper and ext values on every function, parameter and check column; 0 differ in file_total only. Repos for a Linux retry: 0.

Time per ok repo: median 57s, max 628s.

### Replication against the artifact CSV (unchanged query)

| Metric | repos exact | within 5% | within 15% | median rel. diff |
|---|---|---|---|---|
| file_total | 165/286 | 209 | 248 | 0.0% |
| fun_total | 156/286 | 195 | 235 | 0.0% |
| par_total | 154/286 | 198 | 232 | 0.0% |
| par_ann | 166/286 | 203 | 235 | 0.0% |
| tc_ann | 221/286 | 229 | 243 | 0.0% |
| tc_unann | 234/286 | 237 | 244 | 0.0% |
| par_prim_total | 180/286 | 212 | 239 | 0.0% |
| rfs_total | 283/286 | 283 | 283 | 0.0% |
| trans_total | 217/286 | 221 | 233 | 0.0% |

### Check rates, paper vs validators (286 repos, includes schema-1 records)

| Population | paper definition | + validators | Δ (pp) |
|---|---|---|---|
| annotated parameters | 2.13% (4272/200316) | 2.15% (4302/200316) | 0.01 |
| unannotated parameters | 2.55% (8914/349378) | 2.56% (8932/349378) | 0.01 |
| annotated primitive parameters | 0.49% (287/58840) | 0.49% (289/58840) | 0.00 |
| RFS functions | 2.38% (2/84) | 2.38% (2/84) | 0.00 |
| transition functions | 9.18% (749/8156) | 9.18% (749/8156) | 0.00 |

Per-project means (paper's style): annotated 2.02% vs 2.09% with validators.

Repos importing a listed validator in project code: 28/286; validator calls total 312; params newly counted: annotated 30, unannotated 18.
Within validator-using repos: annotated 2.17% -> 2.23%.

### C sample attrition and failures

clone_failed = repo deleted or private now; no_commit_before_cutoff = history rewritten since 2024. These are attrition of the sample, not method failures.

- ngneat/helipopper: clone_failed (server-night) remote: Repository not found. fatal: Authentication failed for 'https://github.com/ngneat/helipopper.git/'
- prisma/prisma: no_commit_before_cutoff (server-night) 
- mohebifar/vidact: no_commit_before_cutoff (server-night) 
- chromedevtools/devtools-frontend: db_failed (server-night)  command: [] A fatal error occurred: Exit status 1 from command: [~/tc-probe/tools/codeql/javascript/tools/autobuild.sh]
- intelligo-io/intelligo: no_commit_before_cutoff (server-night) 
- snyk/cli: query_paper_timeout (server-night) s/type_annotations_js.ql. Starting evaluation of getting-started/codeql-extra-queries-javascript/type_annotations_js.ql.
- entria/entria-fullstack: clone_failed (server-night) remote: Repository not found. fatal: Authentication failed for 'https://github.com/entria/entria-fullstack.git/'
- tokuda109/next-cookie: clone_failed (server-night) remote: Repository not found. fatal: Authentication failed for 'https://github.com/tokuda109/next-cookie.git/'
- iammatthias/.com: no_commit_before_cutoff (server-night) 
- ngneat/svg-icon: clone_failed (server-night) remote: Repository not found. fatal: Authentication failed for 'https://github.com/ngneat/svg-icon.git/'
- zhangxiangliang/stock-api: no_commit_before_cutoff (server-night) 
- styxlab/next-cms-ghost: clone_failed (server-night) remote: Repository not found. fatal: Authentication failed for 'https://github.com/styxlab/next-cms-ghost.git/'
- layerhub-io/react-design-editor: clone_failed (server-night) remote: Repository not found. fatal: Authentication failed for 'https://github.com/layerhub-io/react-design-editor.git/'
- lensapp/lens: db_failed (server-night) -command must specify a "clean" build which compiles all the source code files without reusing existing build artefacts.

