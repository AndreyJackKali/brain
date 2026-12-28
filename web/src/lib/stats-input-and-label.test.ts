import { describe, expect, it } from 'vitest'
import { parseStats, statLabel, type Stat } from './stats'

describe('parseStats and statLabel runtime input and formatting guards', () => {
  it('returns undefined on non-string or oversized payloads and accepts whitespace before a UTF-8 BOM', () => {
    expect(parseStats(null as unknown as string)).toBeUndefined()
    expect(parseStats(42 as unknown as string)).toBeUndefined()
    expect(parseStats(`{"date":"2026-11-12","x":{"followers":1},"pad":"${'a'.repeat(300_000)}"}`)).toBeUndefined()

    const withLeadingSpaceAndBom = '  \n\uFEFF{"date":"2026-11-12","x":{"followers":120}}'
    expect(parseStats(withLeadingSpaceAndBom)).toEqual({
      date: '2026-11-12',
      stats: [{ source: 'x', metric: 'followers', value: 120 }],
    })
  })

  it('collapses repeated/edge underscores and strips control or format characters in statLabel', () => {
    expect(statLabel({ source: 'github', metric: '__public__repos__', value: 4 })).toBe('public repos on github')
    expect(statLabel({ source: 'x', metric: 'followers\u200b\n', value: 10 })).toBe('followers on x')
    expect(statLabel(null as unknown as Stat)).toBe('')
  })
})
