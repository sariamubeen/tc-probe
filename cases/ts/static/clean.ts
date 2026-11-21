// Negative control: every tool must report nothing for this file.
export function id(s: string): string {
  return s;
}
id("x"); // @boundary
