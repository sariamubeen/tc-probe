import { sink } from "../lib/sink";

// Simplified from Listing 2 of Troppmann et al.: immer's incomplete fix for CVE-2020-28477.
// The strict comparison blocks the string "__proto__" but not ["__proto__"], which a
// property access later coerces back to "__proto__" (the bypass, CVE-2021-23436).
export type Patch = { op: "replace" | "add"; path: string[]; value: unknown };

export function applyPatches<T>(draft: T, patches: Patch[]): T {
  patches.forEach((patch) => {
    const { path } = patch;
    let base: any = draft;
    for (let i = 0; i < path.length - 1; i++) {
      const p = path[i];
      if (p === "__proto__" || p === "constructor") throw new Error("blocked: reserved key");
      sink(`path[${i}]`, p);
      base = base[p];
    }
    base[path[path.length - 1]] = patch.value;
  });
  return draft;
}

export function isPolluted(): boolean {
  return Object.prototype.hasOwnProperty.call(Object.prototype, "polluted");
}
