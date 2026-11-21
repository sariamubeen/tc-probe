export function f3(x: string) { if (typeof x === "string") { return x; } return ""; } // paper TC
export function f4(x: string) { return other.parse(x); }             // no validator import: not counted
declare const other: any;
