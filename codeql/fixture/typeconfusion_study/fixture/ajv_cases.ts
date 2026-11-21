import Ajv from "ajv";
const ajv = new Ajv();
const check = ajv.compile({ type: "number" });
export function f6(x: number) { return check(x); }                    // compiled validator: counted
