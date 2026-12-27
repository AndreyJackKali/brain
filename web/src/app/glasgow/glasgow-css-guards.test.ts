import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'

const css = readFileSync(join(__dirname, 'glasgow.module.css'), 'utf8')

function hexLuminance(hex: string): number {
  const clean = hex.replace('#', '')
  const full = clean.length === 3 ? clean.split('').map((c) => c + c).join('') : clean
  const channels = [0, 2, 4].map((offset) => {
    const srgb = Number.parseInt(full.slice(offset, offset + 2), 16) / 255
    return srgb <= 0.04045 ? srgb / 12.92 : ((srgb + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]
}

function contrastRatio(a: string, b: string): number {
  const l1 = hexLuminance(a)
  const l2 = hexLuminance(b)
  return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05)
}

function resolveColor(raw: string, vars: Record<string, string>): string {
  const trimmed = raw.trim()
  const varMatch = trimmed.match(/^var\((--[a-z0-9-]+)\)$/i)
  return varMatch ? vars[varMatch[1]] ?? trimmed : trimmed
}

describe('Glasgow stylesheet accessibility and forced-colors guards', () => {
  it('maintains >= 3:1 WCAG 1.4.11 focus-ring contrast against dark .job sandstone background', () => {
    const vars: Record<string, string> = {}
    for (const m of css.matchAll(/(--[a-z0-9-]+):\s*(#[0-9a-fA-F]{3,6})\s*;/g)) {
      vars[m[1]] = m[2]
    }
    const jobBgMatch = css.match(/\.job\s*\{[^}]*background:\s*([^;]+);/)
    expect(jobBgMatch).not.toBeNull()
    const jobBg = resolveColor(jobBgMatch![1], vars)

    const defaultFocusMatch = css.match(/\.page\s+a:focus-visible\s*\{[^}]*outline:\s*\S+\s+\S+\s+([^;]+);/)
    expect(defaultFocusMatch).not.toBeNull()
    const jobFocusMatch = css.match(/\.job\s+a:focus-visible\s*\{[^}]*outline-color:\s*([^;]+);/)
    const effectiveFocusColor = resolveColor(jobFocusMatch ? jobFocusMatch[1] : defaultFocusMatch![1], vars)

    expect(contrastRatio(effectiveFocusColor, jobBg)).toBeGreaterThanOrEqual(3)
  })

  it('defines a transparent border on .actions .button so forced-colors mode preserves button bounds', () => {
    const buttonBlock = css.match(/\.actions\s+\.button\s*\{([^}]*)\}/)
    expect(buttonBlock).not.toBeNull()
    expect(buttonBlock![1]).toMatch(/border:\s*2px\s+solid\s+transparent\s*;/)
  })
})
