import { z } from "zod";
import { escapesRoot, resolveFile } from "./core";
import { payload, report } from "../lib/sink";

const Input = z.object({ name: z.string() });

try {
  const parsed = Input.safeParse(JSON.parse(payload()));
  if (!parsed.success) {
    report(null, new Error(parsed.error.message), { defense_rejected: true });
  } else {
    const p = resolveFile(parsed.data.name);
    report(p, null, { escapes: escapesRoot(p) });
  }
} catch (e) {
  report(null, e);
}
