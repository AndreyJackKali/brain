import { describe, expect, it } from 'vitest'
import { BRAIN_URL, PRESENCE, TINY_LINKS, TINY_MINT, WALLET, X_FOLLOW_URL, X_MENTION_URL } from './presence'

const BASE58_RE = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/

describe('presence immutability and canonical link invariants', () => {
  it('deep-freezes PRESENCE and TINY_LINKS so runtime mutations cannot corrupt shared links', () => {
    expect(Object.isFrozen(PRESENCE)).toBe(true)
    expect(Object.isFrozen(TINY_LINKS)).toBe(true)
    for (const entry of PRESENCE) {
      expect(Object.isFrozen(entry)).toBe(true)
    }
    for (const link of TINY_LINKS) {
      expect(Object.isFrozen(link)).toBe(true)
    }

    expect(() => {
      ;(PRESENCE as unknown as PresenceMutable[]).push(PRESENCE[0] as unknown as PresenceMutable)
    }).toThrow(TypeError)
    expect(() => {
      ;(PRESENCE[0] as unknown as PresenceMutable).href = 'https://evil.example'
    }).toThrow(TypeError)
    expect(() => {
      ;(TINY_LINKS[0] as { href: string }).href = 'https://evil.example'
    }).toThrow(TypeError)
  })

  it('pins unique presence kinds, valid Base58 Solana identifiers, and HTTPS URLs', () => {
    expect(WALLET).toMatch(BASE58_RE)
    expect(TINY_MINT).toMatch(BASE58_RE)
    expect(BRAIN_URL.startsWith('https://')).toBe(true)
    expect(X_FOLLOW_URL.startsWith('https://x.com/')).toBe(true)
    expect(X_MENTION_URL.startsWith('https://x.com/')).toBe(true)

    const kinds = PRESENCE.map((p) => p.kind)
    expect(new Set(kinds).size).toBe(PRESENCE.length)
    for (const entry of PRESENCE) {
      expect(entry.href.startsWith('https://')).toBe(true)
    }
    for (const link of TINY_LINKS) {
      expect(link.href).toContain(TINY_MINT)
      expect(link.href.startsWith('https://')).toBe(true)
    }
  })
})

type PresenceMutable = { href: string }
