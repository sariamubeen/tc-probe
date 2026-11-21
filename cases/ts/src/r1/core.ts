import { sink } from "../lib/sink";

// Listing 1 of Troppmann et al., "Typed and Confused" (ASE 2024).
// One deviation: `secret` is typed Record<string, string>. With the object literal type,
// `secret[username]` does not compile under --strict (TS7053), unrelated to the attack.
export function foo(username: string): string {
  const secret: Record<string, string> = { admin: "secret", Alice: "foo" };
  // Input validation
  if (username !== "admin") {
    sink("secret[username]", username);
    return secret[username];
  } else {
    throw new Error("Not allowed");
  }
}
