import { z } from "zod";
import { foo } from "./core";
import { payload, report } from "../lib/sink";

// Defense: a zod schema validates the request body before it reaches foo().
const Input = z.object({ name: z.string() });

try {
  const parsed = Input.safeParse(JSON.parse(payload()));
  if (!parsed.success) {
    report(null, new Error(parsed.error.message), { defense_rejected: true });
  } else {
    report(foo(parsed.data.name), null);
  }
} catch (e) {
  report(null, e);
}
