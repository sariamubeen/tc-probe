import { z } from "zod";
import { applyPatches, isPolluted } from "./core";
import { payload, report } from "../lib/sink";

// Defense: the patch list is validated so every path segment must be a string.
const Input = z.object({
  draft: z.unknown(),
  patches: z.array(
    z.object({ op: z.enum(["replace", "add"]), path: z.array(z.string()), value: z.unknown() }),
  ),
});

try {
  const parsed = Input.safeParse(JSON.parse(payload()));
  if (!parsed.success) {
    report(null, new Error(parsed.error.message), { defense_rejected: true, polluted: isPolluted() });
  } else {
    const result = applyPatches(parsed.data.draft, parsed.data.patches);
    report(result, null, { polluted: isPolluted() });
  }
} catch (e) {
  report(null, e, { polluted: isPolluted() });
}
