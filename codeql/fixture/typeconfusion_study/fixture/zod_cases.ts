import { z } from "zod";
const S = z.string();
export function f1(x: string) { return S.parse(x); }                 // validator: counted
export function f2(x: string) { return JSON.parse(x); }              // JSON.parse: not counted
export function f7(o: { a: string }) { return S.safeParse(o.a); }    // property read: counted
export function g1(x) { return S.parse(x); }                         // unannotated, validator: counted
