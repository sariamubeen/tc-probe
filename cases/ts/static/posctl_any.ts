// Positive control for the no-unsafe-* lint rules: an any value used unsafely.
declare const v: any;
export const n: number = v.foo; // @boundary
