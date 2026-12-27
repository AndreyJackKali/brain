import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

const eslintConfig = Object.freeze(
  defineConfig([
    ...nextVitals,
    ...nextTs,
    // Override default ignores of eslint-config-next and include generated test/deploy dirs.
    globalIgnores([
      ".next/**",
      "out/**",
      "build/**",
      "coverage/**",
      ".vercel/**",
      "next-env.d.ts",
    ]),
  ]),
);

export default eslintConfig;
