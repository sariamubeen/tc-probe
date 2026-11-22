# tc-probe results

Generated 2026-11-22T15:57:19+01:00 from `results/`.

Run state:

- heartbeat_codeql.json: 247 finished, None remaining, None/h (at 2026-11-21T06:21:18, host clock)
- heartbeat_codeql_laptop.json: 938 finished, 7542 remaining, 204.2/h (at 2026-11-22T15:45:12, host clock)
- heartbeat_codeql_server-retry.json: 6 finished, 0 remaining, 54.3/h, stopped: list exhausted (at 2026-11-22T15:53:45, host clock)
- heartbeat_codeql_server.json: 210 finished, 8638 remaining, 45.9/h (at 2026-11-22T15:43:58, host clock)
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

CodeQL CLI 2.16.2 bundle (artifact README version). One shared random order of the 9935 eligible artifact TS repos (batch 1 = seed 20261121 sample of 300, then the rest shuffled with seed 20261122); each repo at its last commit before 2024-06-03. For the paper only if Dominic agrees.

Both extensions are lower bounds: `ext` counts a parameter only if it, or a property read of it, flows into a validator call in the same function; `entry` adds Nest parameters typed by a DTO with class-validator rules in a project that installs a ValidationPipe, and values passed on after a validator call.

3685 repos attempted: clone_failed 55, db_failed 34, db_timeout 12, no_commit_before_cutoff 28, ok 3555, query_entry_failed 1.
Replication gate (first 5 ok repos, par_total and par_ann within 15%): **PASSED**.

### Hosts

| Source | Host | End | Records | ok | Order range | Gaps | Median s/repo |
|---|---|---|---|---|---|---|---|
| codeql_v2_laptop.jsonl | laptop | front | 2389 | 2298 | [0, 2389] | 0 | 65 |
| codeql_v2_server.jsonl | server | back | 1296 | 1251 | [8639, 9934] | 0 | 65 |
| codeql.jsonl | server-night | sample | 300 | 286 | [0, 299] | 0 | 57 |
| codeql_v2_server-retry.jsonl | server-retry | retry | 6 | 5 | [428, 1813] | 0 | 98 |

Host equivalence: 280/284 repos analysed by two runs at the same commit give identical paper and ext values on every function, parameter and check column; 2 differ in file_total only. Repos for a Linux retry: 0.
- DIFF pmndrs/maath ['server-night', 'laptop']: {'paper': {'trans_total': (13, 6)}, 'ext': {'trans_total': (13, 6)}}
- DIFF solidjs-community/solid-primitives ['server-night', 'laptop']: {'paper': {'trans_total': (137, 132)}, 'ext': {'trans_total': (137, 132)}}
- DIFF avkonst/hookstate ['server-night', 'laptop']: {'paper': {'trans_total': (20, 18)}, 'ext': {'trans_total': (20, 18)}}
- DIFF johnsoncodehk/volar ['server-night', 'laptop']: {'paper': {'trans_total': (92, 84)}, 'ext': {'trans_total': (92, 84)}}

Time per ok repo: median 65s, max 980s.

### Replication against the artifact CSV (unchanged query)

| Metric | repos exact | within 5% | within 15% | median rel. diff |
|---|---|---|---|---|
| file_total | 2102/3555 | 2621 | 3029 | 0.0% |
| fun_total | 1985/3555 | 2558 | 2934 | 0.0% |
| par_total | 1956/3555 | 2541 | 2919 | 0.0% |
| par_ann | 2063/3555 | 2547 | 2925 | 0.0% |
| tc_ann | 2771/3555 | 2849 | 3024 | 0.0% |
| tc_unann | 2878/3555 | 2946 | 3025 | 0.0% |
| par_prim_total | 2234/3555 | 2585 | 2907 | 0.0% |
| rfs_total | 3495/3555 | 3495 | 3500 | 0.0% |
| trans_total | 2692/3555 | 2798 | 2987 | 0.0% |

### Check rates, all three queries (3554 repos)

| Population | paper definition | + validators | + entry points | Δ total (pp) |
|---|---|---|---|---|
| annotated parameters | 1.88% (50993/2711414) | 1.90% (51462/2711414) | 1.91% (51811/2711414) | 0.03 |
| unannotated parameters | 2.21% (87752/3969854) | 2.22% (87997/3969854) | 2.22% (88001/3969854) | 0.01 |
| annotated primitive parameters | 0.58% (4666/800839) | 0.59% (4708/800839) | 0.59% (4744/800839) | 0.01 |
| RFS functions | 6.39% (101/1581) | 6.39% (101/1581) | n/a | 0.00 |
| transition functions | 7.56% (6532/86415) | 7.59% (6557/86415) | n/a | 0.03 |

### Check rates, paper vs validators (3555 repos, includes schema-1 records)

| Population | paper definition | + validators | Δ (pp) |
|---|---|---|---|
| annotated parameters | 1.89% (51643/2736703) | 1.90% (52113/2736703) | 0.02 |
| unannotated parameters | 2.21% (87898/3977607) | 2.22% (88143/3977607) | 0.01 |
| annotated primitive parameters | 0.58% (4730/810023) | 0.59% (4772/810023) | 0.01 |
| RFS functions | 6.38% (101/1583) | 6.38% (101/1583) | 0.00 |
| transition functions | 7.59% (6639/87498) | 7.62% (6664/87498) | 0.03 |

Per-project means (paper's style): annotated 2.41% vs 2.43% with validators.

Repos importing a listed validator in project code: 289/3555; validator calls total 3070; params newly counted: annotated 470, unannotated 245.
Within validator-using repos: annotated 1.99% -> 2.08%.

### NestJS entry points (3554 repos with the entry query)

- repos with `@Body/@Query/@Param` parameters: 67; such parameters: 2383
- primitive-annotated ones (the Listing 4 pattern): 922 in 50 repos, 0 with an in-function type check; 19 of those repos install no ValidationPipe
- Nest repos with a ValidationPipe: 39/67
- DTO-typed parameters: 504, of which with class-validator rules: 308; counted as checked (rules + pipe): 263
- parameters receiving a value after a validator call: annotated 96, unannotated 4

### C sample attrition and failures

clone_failed = repo deleted or private now; no_commit_before_cutoff = history rewritten since 2024. These are attrition of the sample, not method failures.

- ngneat/helipopper: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- prisma/prisma: no_commit_before_cutoff (laptop) 
- mohebifar/vidact: no_commit_before_cutoff (laptop) 
- chromedevtools/devtools-frontend: db_timeout (laptop) izing database at <root>\work\codeql\typeconfusion_study\chromedevtools__devtools-frontend\db. Running build command: []
- intelligo-io/intelligo: no_commit_before_cutoff (laptop) 
- snyk/cli: db_timeout (laptop) ort for CodeQL database at <root>\work\codeql\typeconfusion_study\snyk__cli\db... Importing TRAP files Merging relations
- entria/entria-fullstack: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- tokuda109/next-cookie: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- iammatthias/.com: no_commit_before_cutoff (laptop) 
- ngneat/svg-icon: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- zhangxiangliang/stock-api: no_commit_before_cutoff (laptop) 
- styxlab/next-cms-ghost: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- layerhub-io/react-design-editor: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- lensapp/lens: db_failed (laptop) -command must specify a "clean" build which compiles all the source code files without reusing existing build artefacts.
- fanduel-oss/refract: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- stryker-mutator/stryker: db_failed (laptop) ot>\tools\codeql\tools\win64\runner.exe, cmd.exe, /C, type, NUL, &&, <root>\tools\codeql\javascript\tools\autobuild.cmd]
- iongion/podman-desktop-companion: no_commit_before_cutoff (laptop) 
- kafkas/firecode: db_failed (laptop) -command must specify a "clean" build which compiles all the source code files without reusing existing build artefacts.
- nikersify/jay: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- sanity-io/sanity: db_timeout (laptop) rging relations Finished writing database (relations: 181.26 MiB; string pool: 28.03 MiB). TRAP import complete (1m19s).
- drwpow/openapi-typescript: db_timeout (laptop) Initializing database at <root>\work\codeql\typeconfusion_study\drwpow__openapi-typescript\db. Running build command: []
- nativescript/nativescript: db_failed (laptop) ot>\tools\codeql\tools\win64\runner.exe, cmd.exe, /C, type, NUL, &&, <root>\tools\codeql\javascript\tools\autobuild.cmd]
- alm-tools/alm: db_failed (laptop) ot>\tools\codeql\tools\win64\runner.exe, cmd.exe, /C, type, NUL, &&, <root>\tools\codeql\javascript\tools\autobuild.cmd]
- ngneat/tailwind: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- web3modal/web3modal: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- tsuk1ko/nhentai-helper: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- officedev/office-add-in-commands: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- snackui/snackui: db_timeout (laptop) ng TRAP import for CodeQL database at <root>\work\codeql\typeconfusion_study\snackui__snackui\db... Importing TRAP files
- bamlab/android-performance-profiler: db_failed (laptop) ot>\tools\codeql\tools\win64\runner.exe, cmd.exe, /C, type, NUL, &&, <root>\tools\codeql\javascript\tools\autobuild.cmd]
- tycrek/ass: no_commit_before_cutoff (laptop) 
- learn-anything/learn-anything: no_commit_before_cutoff (laptop) 
- jarden-digital/react-native-pincode: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- bamlab/flashlight: db_failed (laptop) ot>\tools\codeql\tools\win64\runner.exe, cmd.exe, /C, type, NUL, &&, <root>\tools\codeql\javascript\tools\autobuild.cmd]
- infracost/cloud-pricing-api: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- googleapis/google-api-nodejs-client: db_timeout (laptop) rging relations Finished writing database (relations: 948.34 MiB; string pool: 76.03 MiB). TRAP import complete (1m39s).
- aisuda/amis-editor-demo: db_failed (laptop) ot>\tools\codeql\tools\win64\runner.exe, cmd.exe, /C, type, NUL, &&, <root>\tools\codeql\javascript\tools\autobuild.cmd]
- vytal-io/vytal-extension: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- maidsafe/sn_browser: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- microsoft/sanddance: db_failed (laptop) ot>\tools\codeql\tools\win64\runner.exe, cmd.exe, /C, type, NUL, &&, <root>\tools\codeql\javascript\tools\autobuild.cmd]
- ngneat/error-tailor: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- typed-ember/ember-cli-typescript: db_failed (laptop) ot>\tools\codeql\tools\win64\runner.exe, cmd.exe, /C, type, NUL, &&, <root>\tools\codeql\javascript\tools\autobuild.cmd]
- rainbow-me/rainbowkit: clone_failed (laptop) for <root>/work/codeql/typeconfusion_study/rainbow-me__rainbowkit/src/.git/refs/tags/"@rainbow-me/rainbow-button@0.2.28"
- rsify/jay: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- liskarchive/lisk-elements: db_failed (laptop) ot>\tools\codeql\tools\win64\runner.exe, cmd.exe, /C, type, NUL, &&, <root>\tools\codeql\javascript\tools\autobuild.cmd]
- iammatthias/com: no_commit_before_cutoff (laptop) 
- divriots/browser-vite: db_failed (laptop) ot>\tools\codeql\tools\win64\runner.exe, cmd.exe, /C, type, NUL, &&, <root>\tools\codeql\javascript\tools\autobuild.cmd]
- dbeaver/cloudbeaver: db_timeout (laptop) .json Initializing database at <root>\work\codeql\typeconfusion_study\dbeaver__cloudbeaver\db. Running build command: []
- spinnaker/deck: db_timeout (laptop) rging relations Finished writing database (relations: 170.66 MiB; string pool: 22.03 MiB). TRAP import complete (58.7s).
- nukeop/nuclear: no_commit_before_cutoff (laptop) 
- docker/login-action: query_entry_failed (laptop) 5a00000, 20971520, 0) failed; error='The paging file is too small for this operation to complete' (DOS error/errno=1455)
- linagora/twake: no_commit_before_cutoff (laptop) 
- talentlessguy/tinyhttp: db_failed (laptop) Initializing database at <root>\work\codeql\typeconfusion_study\talentlessguy__tinyhttp\db.
- framer/monobase: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- elevensymbols/orca: no_commit_before_cutoff (laptop) 
- zupit/charlescd: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- app-generator/api-server-nodejs: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- microsoft/onnxjs: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- iobroker/iobroker.js-controller: clone_failed (laptop) ion_study/iobroker__iobroker.js-controller/src/.git/refs/tags/v"4.0.0-alpha.9-20211115-5dac659e".lock': Invalid argument
- nestjs/serverless-core: clone_failed (laptop) fatal: could not read Username for 'https://github.com': terminal prompts disabled
- dsznajder/vscode-es7-javascript-react-snippets: no_commit_before_cutoff (laptop) 
- ... 70 more (see codeql_merged.jsonl)

