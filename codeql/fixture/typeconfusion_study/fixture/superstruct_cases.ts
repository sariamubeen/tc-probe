import { assert, string } from "superstruct";
export function f5(x: string) { assert(x, string()); return x; }     // plain call: counted
