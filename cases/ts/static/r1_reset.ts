import "@total-typescript/ts-reset";
// Static view of Listing 1 (Troppmann et al.): is the any -> string boundary flagged?
// Diagnostics count only on lines marked @boundary.
export function foo(username: string): string {
  const secret: Record<string, string> = { admin: "secret", Alice: "foo" };
  if (username !== "admin") {
    return secret[username];
  }
  throw new Error("Not allowed");
}
const input = JSON.parse('{"name":["admin"]}'); // @boundary
foo(input.name); // @boundary
