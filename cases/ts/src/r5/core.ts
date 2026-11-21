import * as path from "node:path";
import { sink } from "../lib/sink";

// Path-traversal filter that relies on the parameter being a string.
// With an array, Array.prototype.includes("..") looks for an element equal to "..",
// so the filter passes, and string concatenation then coerces the array back.
export const ROOT = "/srv/files/";

export function resolveFile(name: string): string {
  if (name.includes("..")) throw new Error("blocked: traversal");
  sink("name", name);
  return path.posix.normalize(ROOT + name);
}

export function escapesRoot(p: string): boolean {
  return !p.startsWith(ROOT);
}
