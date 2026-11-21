| Row | Defense | Kind | Outcome | Predicted | Consequence / reason |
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
| R1 Listing 1 (TS) | typescript-eslint no-unsafe-* | static | **S** | S | flagged: @typescript-eslint/no-unsafe-argument, @typescript-eslint/no-unsafe-assignment, @typescript-eslint/no-unsafe-member-access |
| R3 Listing 4 NestJS (TS) | tsc --strict | static | **P** | P | no diagnostic at the boundary |
| R3 Listing 4 NestJS (TS) | typescript-eslint no-unsafe-* | static | **P** | P | no diagnostic at the boundary |
| R4 Listing 1 (Py) | mypy --strict | static | **P** | P | no diagnostic at the boundary |
| R4 Listing 1 (Py) | mypy --strict --disallow-any-expr | static | **S** | S | flagged: misc |
| R4 Listing 1 (Py) | pyright 1.1.414 strict | static | **P** | P | no diagnostic at the boundary |
