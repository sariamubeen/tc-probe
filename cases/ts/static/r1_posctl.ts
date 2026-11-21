// Positive control for tsc: a direct ill-typed call must be rejected (TS2345).
export function foo(username: string): string {
  return username;
}
foo(["admin"]); // @boundary
