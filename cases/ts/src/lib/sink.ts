// Instrumentation shared by all runtime cases.
// sink() records the runtime type of a value at the point where the code uses it,
// so the harness can tell "the attack value arrived unchanged" from "it was coerced".

export type SinkRecord = { label: string; type: string; isArray: boolean; value: unknown };

export const SINK: SinkRecord[] = [];

export function sink(label: string, value: unknown): void {
  SINK.push({ label, type: typeof value, isArray: Array.isArray(value), value });
}

export function payload(): string {
  const p = process.argv[2];
  if (p === undefined) throw new Error("missing payload argument");
  return p;
}

function describeError(error: unknown): { name: string; message: string } | null {
  if (error === null || error === undefined) return null;
  if (error instanceof Error) return { name: error.constructor.name, message: error.message };
  return { name: typeof error, message: String(error) };
}

// Prints exactly one JSON line; the harness reads the last line of stdout.
export function report(result: unknown, error: unknown, extra: Record<string, unknown> = {}): void {
  const line = JSON.stringify({
    sink: SINK,
    result: result === undefined ? null : result,
    error: describeError(error),
    ...extra,
  });
  process.stdout.write(line + "\n");
}
