import { readFileSync } from "node:fs"
import { join } from "node:path"
import { describe, expect, it } from "vitest"

describe("public/robots.txt RFC 9309 crawler and discovery directives", () => {
  const raw = readFileSync(join(__dirname, "../../public/robots.txt"), "utf8")

  it("uses LF line endings, explicitly allows /.well-known/, disallows /api/, and names canonical HTTPS sitemap", () => {
    expect(raw.includes("\r")).toBe(false)
    const lines = raw
      .split("\n")
      .map((l) => l.trim())
      .filter((l) => l.length > 0 && !l.startsWith("#"))

    expect(lines[0]).toBe("User-agent: *")
    expect(lines).toContain("Allow: /")
    expect(lines).toContain("Allow: /.well-known/")
    expect(lines).toContain("Disallow: /api/")
    expect(lines).not.toContain("Disallow: /_next/static/")
    expect(lines).toContain("Sitemap: https://tinyterminal.wiki/sitemap.xml")
  })
})
