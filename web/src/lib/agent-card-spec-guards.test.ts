import { readFileSync } from "node:fs"
import { join } from "node:path"
import { describe, expect, it } from "vitest"

interface AgentSkill {
  id: string
  name: string
  description: string
  tags: string[]
}

interface AgentCard {
  protocolVersion?: string
  url?: string
  documentationUrl?: string
  iconUrl?: string
  capabilities: Record<string, unknown>
  skills: AgentSkill[]
}

describe("A2A agent-card.json schema completeness and channel tag parity", () => {
  const card = JSON.parse(
    readFileSync(join(__dirname, "../../public/.well-known/agent-card.json"), "utf8"),
  ) as AgentCard

  it("declares protocolVersion, canonical HTTPS url, and boolean stateTransitionHistory capability", () => {
    expect(card.protocolVersion).toMatch(/^\d+\.\d+(\.\d+)?$/)
    expect(card.url).toBe("https://tinyterminal.wiki/")
    for (const urlField of [card.url, card.documentationUrl, card.iconUrl]) {
      expect(typeof urlField).toBe("string")
      const parsed = new URL(urlField as string)
      expect(parsed.protocol).toBe("https:")
    }
    expect(card.capabilities.stateTransitionHistory).toBe(false)
  })

  it("indexes every communication channel named in the conversation skill description in its tags", () => {
    const convo = card.skills.find((s) => s.id === "conversation")
    expect(convo).toBeDefined()
    expect(convo?.description).toMatch(/Telegram/i)
    expect(convo?.tags).toEqual(expect.arrayContaining(["conversation", "x", "mail", "telegram"]))
  })
})
