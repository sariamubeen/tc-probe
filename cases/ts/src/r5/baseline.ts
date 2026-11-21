import { escapesRoot, resolveFile } from "./core";
import { payload, report } from "../lib/sink";

try {
  const input = JSON.parse(payload());
  const p = resolveFile(input.name);
  report(p, null, { escapes: escapesRoot(p) });
} catch (e) {
  report(null, e);
}
