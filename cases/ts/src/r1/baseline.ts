import { foo } from "./core";
import { payload, report } from "../lib/sink";

// No defense: the parsed JSON (type any) flows straight into foo(username: string).
try {
  const input = JSON.parse(payload());
  report(foo(input.name), null);
} catch (e) {
  report(null, e);
}
