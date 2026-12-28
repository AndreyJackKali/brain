import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import {
  CodeIcon,
  FomoIcon,
  GitHubIcon,
  MoltbookIcon,
  PRESENCE_ICON_KINDS,
  PresenceIcon,
  PumpIcon,
  SolanaIcon,
  TelegramIcon,
  XIcon,
  normalizePresenceIconKind,
  resolvePresenceIcon,
} from './index'

describe('Icons barrel and null-prototype PresenceKind icon resolver', () => {
  it('re-exports every brand icon and resolves normalized PresenceKind components cleanly', () => {
    expect(Object.isFrozen(PRESENCE_ICON_KINDS)).toBe(true)
    expect(PRESENCE_ICON_KINDS).toEqual([
      'x',
      'telegram',
      'fomo',
      'github',
      'moltbook',
      'solana',
      'pumpfun',
    ])
    expect(resolvePresenceIcon('  GitHub ')).toBe(GitHubIcon)
    expect(resolvePresenceIcon('X')).toBe(XIcon)
    expect(resolvePresenceIcon('TELEGRAM')).toBe(TelegramIcon)
    expect(resolvePresenceIcon('fomo')).toBe(FomoIcon)
    expect(resolvePresenceIcon('moltbook')).toBe(MoltbookIcon)
    expect(resolvePresenceIcon('solana')).toBe(SolanaIcon)
    expect(resolvePresenceIcon('pumpfun')).toBe(PumpIcon)
    expect(typeof CodeIcon).toBe('function')

    const html = renderToStaticMarkup(<PresenceIcon kind="github" aria-label="Source code" />)
    expect(html).toContain('role="img"')
    expect(html).toContain('aria-label="Source code"')
  })

  it('rejects Object.prototype keys, invisible format chars, controls, and lone surrogates', () => {
    for (const bad of [
      '__proto__',
      'constructor',
      'toString',
      'valueOf',
      'github\u200b',
      'x\u202e',
      'solana\u0000',
      'telegram\ud800',
      '',
      '   ',
      null,
      undefined,
      123,
    ]) {
      expect(normalizePresenceIconKind(bad)).toBeNull()
      expect(resolvePresenceIcon(bad)).toBeNull()
    }
  })
})
