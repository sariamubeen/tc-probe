import { applyPatches, isPolluted } from "./core";
import { payload, report } from "../lib/sink";

// No defense: patches parsed from JSON (type any) reach applyPatches(…, patches: Patch[]).
try {
  const input = JSON.parse(payload());
  const result = applyPatches(input.draft, input.patches);
  report(result, null, { polluted: isPolluted() });
} catch (e) {
  report(null, e, { polluted: isPolluted() });
}
