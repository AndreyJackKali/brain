import { fileURLToPath } from "node:url"
import { defineConfig } from "vitest/config"

// Unit tests for the data-mapping code in src/lib (and a few server-rendered
// sections): no browser, no network. `npm test`.
const srcDir = fileURLToPath(new URL("./src", import.meta.url))

const vitestConfig = defineConfig({
  resolve: { alias: Object.freeze({ "@": srcDir }) },
  esbuild: { jsx: "automatic" },
  test: Object.freeze({
    include: Object.freeze(["src/**/*.test.ts", "src/**/*.test.tsx"]) as unknown as string[],
    environment: "node",
    restoreMocks: true,
    unstubGlobals: true,
  }),
})

export default Object.freeze(vitestConfig)
