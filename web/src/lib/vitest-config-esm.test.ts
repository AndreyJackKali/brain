import { execFileSync } from "node:child_process"
import path from "node:path"
import { fileURLToPath, pathToFileURL } from "node:url"
import { describe, expect, it } from "vitest"

const hereDir = path.dirname(fileURLToPath(import.meta.url))
const webRoot = path.resolve(hereDir, "../..")
const configPath = path.join(webRoot, "vitest.config.mts")

describe("vitest.config.mts native ESM compatibility and mock isolation defaults", () => {
  it("loads cleanly under native Node ESM without CJS __dirname ReferenceError", () => {
    const out = execFileSync(
      process.execPath,
      [
        "--experimental-strip-types",
        "--input-type=module",
        "-e",
        `const cfg = (await import(${JSON.stringify(configPath)})).default; process.stdout.write(JSON.stringify({ alias: cfg.resolve?.alias?.['@'], restoreMocks: cfg.test?.restoreMocks, unstubGlobals: cfg.test?.unstubGlobals, frozen: Object.isFrozen(cfg) }));`,
      ],
      { cwd: webRoot, encoding: "utf8" },
    )
    const parsed = JSON.parse(out) as {
      alias: string
      restoreMocks: boolean
      unstubGlobals: boolean
      frozen: boolean
    }
    expect(parsed.alias).toBe(path.join(webRoot, "src"))
    expect(parsed.restoreMocks).toBe(true)
    expect(parsed.unstubGlobals).toBe(true)
    expect(parsed.frozen).toBe(true)
  })

  it("exposes frozen config with @ alias pointing to web/src and global/mock cleanup enabled", async () => {
    const loaded = (await import(pathToFileURL(configPath).href)) as {
      default: {
        resolve?: { alias?: Record<string, string> }
        test?: { restoreMocks?: boolean; unstubGlobals?: boolean }
      }
    }
    const vitestConfig = loaded.default
    expect(Object.isFrozen(vitestConfig)).toBe(true)
    expect(vitestConfig.resolve?.alias?.["@"]).toBe(path.join(webRoot, "src"))
    expect(vitestConfig.test?.restoreMocks).toBe(true)
    expect(vitestConfig.test?.unstubGlobals).toBe(true)
  })
})
