import path from "node:path"
import { fileURLToPath } from "node:url"
import { ESLint } from "eslint"
import { describe, expect, it } from "vitest"
import eslintConfig from "../../eslint.config.mjs"

const hereDir = path.dirname(fileURLToPath(import.meta.url))
const webRoot = path.resolve(hereDir, "../..")

describe("eslint.config.mjs generated artifact ignores and immutability", () => {
  it("ignores generated coverage and .vercel artifacts while still linting src files", async () => {
    const eslint = new ESLint({ cwd: webRoot })
    expect(await eslint.isPathIgnored(path.join(webRoot, "coverage/lcov-report/index.js"))).toBe(true)
    expect(await eslint.isPathIgnored(path.join(webRoot, ".vercel/output/static/chunk.js"))).toBe(true)
    expect(await eslint.isPathIgnored(path.join(webRoot, ".next/server/app/page.js"))).toBe(true)
    expect(await eslint.isPathIgnored(path.join(webRoot, "out/index.html"))).toBe(true)
    expect(await eslint.isPathIgnored(path.join(webRoot, "src/lib/utils.ts"))).toBe(false)
  })

  it("freezes the exported flat-config array against runtime mutation", () => {
    expect(Array.isArray(eslintConfig)).toBe(true)
    expect(Object.isFrozen(eslintConfig)).toBe(true)
  })
})
