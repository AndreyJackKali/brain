import { readFileSync } from "node:fs"
import { join } from "node:path"
import { describe, expect, it } from "vitest"
import { BRAIN_URL, PRESENCE } from "./presence"

interface RegistrationService {
  name: string
  endpoint: string
  version?: string
}

interface AgentRegistration {
  type: string
  image: string
  services: RegistrationService[]
}

describe("ERC-8004 agent-registration.json channel parity and HTTPS endpoint hygiene", () => {
  const reg = JSON.parse(
    readFileSync(join(__dirname, "../../public/.well-known/agent-registration.json"), "utf8"),
  ) as AgentRegistration

  it("uses A2A protocol version 0.3.0 and credential-free HTTPS URLs across image and services", () => {
    const a2a = reg.services.find((s) => s.name === "A2A")
    expect(a2a?.version).toBe("0.3.0")

    const names = reg.services.map((s) => s.name)
    expect(new Set(names).size).toBe(names.length)

    for (const rawUrl of [reg.image, ...reg.services.map((s) => s.endpoint)]) {
      const parsed = new URL(rawUrl)
      expect(parsed.protocol).toBe("https:")
      expect(parsed.username).toBe("")
      expect(parsed.password).toBe("")
    }
  })

  it("lists canonical github, x, telegram, and moltbook endpoints matching src/lib/presence.ts", () => {
    const byName = new Map(reg.services.map((s) => [s.name, s.endpoint]))
    expect(byName.get("github")).toBe(BRAIN_URL)
    for (const kind of ["x", "telegram", "moltbook"] as const) {
      const expected = PRESENCE.find((p) => p.kind === kind)?.href
      expect(expected).toBeTruthy()
      expect(byName.get(kind)).toBe(expected)
    }
  })
})
