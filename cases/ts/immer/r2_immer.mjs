// Real immer, version-agnostic. Usage: node r2_immer.mjs <module-specifier> <json>
// json = {"draft": ..., "patches": [...]}
// Prints one JSON line. Run every input in a fresh process: pollution is global.
// Era handling: enablePatches() exists from immer 6; before that patches are always on.
// Both ESM builds and CommonJS builds (via default interop) are accepted.

const [, , spec, body] = process.argv;

function out(obj) {
  process.stdout.write(JSON.stringify(obj) + "\n");
}

function describe(e) {
  return e instanceof Error ? { name: e.constructor.name, message: e.message } : { name: typeof e, message: String(e) };
}

const polluted = () => Object.prototype.hasOwnProperty.call(Object.prototype, "polluted");

let mod;
try {
  mod = await import(spec);
} catch (e) {
  out({ na: "import failed", error: describe(e), polluted: false });
  process.exit(0);
}

const api = typeof mod.applyPatches === "function" ? mod : (mod.default ?? {});
if (typeof api.applyPatches !== "function") {
  out({ na: "applyPatches not exported", error: null, polluted: false });
  process.exit(0);
}

let patchesEnabled = "always";
if (typeof api.enablePatches === "function") {
  api.enablePatches();
  patchesEnabled = "enablePatches()";
}

const input = JSON.parse(body);
let result = null;
let error = null;
try {
  result = api.applyPatches(input.draft, input.patches);
} catch (e) {
  error = describe(e);
}
let safeResult = null;
try {
  safeResult = JSON.parse(JSON.stringify(result));
} catch {
  safeResult = String(result);
}
out({ result: safeResult, error, polluted: polluted(), patches_enabled: patchesEnabled });
