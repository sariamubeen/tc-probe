import { z } from "zod";

const S = z.object({ name: z.string() });

function helper(name: string) { return name.length; }    // gets parsed.name: E2
function helper2(name: string) { return name.length; }   // gets raw body field: not E2
function helper3(v: string) { return v; }                 // gets safeParse(..).data.name: E2

export function handler(body: unknown) {                  // flows into S.parse: ext, not E2
  const parsed = S.parse(body);
  helper(parsed.name);
  helper2((body as any).name);
  const r = S.safeParse(body);
  helper3(r.data.name);
}
