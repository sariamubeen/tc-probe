// Only the three no-unsafe-* rules are enabled, so any finding is attributable to them.
// r1_reset.ts is excluded: ts-reset is a global type augmentation and is checked by tsc only.
import tseslint from "typescript-eslint";

export default [
  {
    files: ["static/**/*.ts"],
    ignores: ["static/r1_reset.ts"],
    languageOptions: {
      parser: tseslint.parser,
      parserOptions: { project: "./tsconfig.static.json", tsconfigRootDir: import.meta.dirname },
    },
    plugins: { "@typescript-eslint": tseslint.plugin },
    rules: {
      "@typescript-eslint/no-unsafe-argument": "error",
      "@typescript-eslint/no-unsafe-assignment": "error",
      "@typescript-eslint/no-unsafe-member-access": "error",
    },
  },
];
