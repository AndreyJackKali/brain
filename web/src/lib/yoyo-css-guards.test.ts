import { existsSync, readFileSync } from "node:fs"
import path from "node:path"
import { fileURLToPath } from "node:url"
import { describe, expect, it } from "vitest"

const hereDir = path.dirname(fileURLToPath(import.meta.url))
const publicDir = path.resolve(hereDir, "../../public")
const yoyoPath = path.join(publicDir, "yoyo.css")

describe("public/yoyo.css static export stylesheet integrity", () => {
  it("contains no broken @import pointing to missing public stylesheets or hardcoded external hosts", () => {
    const css = readFileSync(yoyoPath, "utf8")
    const imports = [...css.matchAll(/@import\s+(?:url\(\s*)?["']?([^"')\s;]+)["']?\s*\)?\s*;/gi)]
    for (const match of imports) {
      const target = match[1]
      expect(target).not.toMatch(/^https?:\/\//i)
      const cleanRel = target.replace(/^\/+/, "")
      expect(existsSync(path.join(publicDir, cleanRel)), `missing imported stylesheet: ${target}`).toBe(true)
    }
    expect(css).toMatch(/h1\s*\{[\s\S]*?color:\s*inherit;/)
  })
})
