import { readFileSync } from "node:fs"
import { join } from "node:path"
import { describe, expect, it } from "vitest"

interface TsConfig {
  compilerOptions: Record<string, unknown>
  include: string[]
  exclude: string[]
}

describe("web/tsconfig.json cross-platform casing and build-artifact exclusions", () => {
  const tsconfig = JSON.parse(
    readFileSync(join(__dirname, "../../tsconfig.json"), "utf8"),
  ) as TsConfig

  it("enforces strict mode with forceConsistentCasingInFileNames and excludes generated artifact directories", () => {
    expect(tsconfig.compilerOptions.strict).toBe(true)
    expect(tsconfig.compilerOptions.forceConsistentCasingInFileNames).toBe(true)
    expect(tsconfig.exclude).toEqual(
      expect.arrayContaining(["node_modules", "out", "build", "coverage", ".vercel"]),
    )
  })
})
