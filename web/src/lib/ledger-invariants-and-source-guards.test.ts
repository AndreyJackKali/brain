import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  LANE_META,
  LANES,
  isValidTotals,
  loadLedger,
  loadTotals,
  zeroTokens,
  type Totals,
} from './ledger'

const savedApi = process.env.MIND_API_URL

afterEach(() => {
  vi.unstubAllGlobals()
  if (savedApi === undefined) delete process.env.MIND_API_URL
  else process.env.MIND_API_URL = savedApi
})

const BASE_TOTALS: Totals = {
  lanes: {
    mascot: {
      calls: 2,
      tokens: { input: 12, output: 8, reasoning: 2, cached: 4, total: 20 },
      first: '2026-12-27T08:00:00Z',
      last: '2026-12-27T09:00:00Z',
    },
    brain: { calls: 0, tokens: zeroTokens() },
  },
  sources: {
    reply: {
      calls: 2,
      tokens: { input: 12, output: 8, reasoning: 2, cached: 4, total: 20 },
      first: '2026-12-27T08:00:00Z',
      last: '2026-12-27T09:00:00Z',
    },
  },
}

describe('ledger token sum, lane chronology, live-source guards, and frozen constants', () => {
  it('enforces input + output === total, first <= last, zero-call consistency, and frozen metadata', () => {
    expect(Object.isFrozen(LANES)).toBe(true)
    expect(Object.isFrozen(LANE_META)).toBe(true)
    expect(Object.isFrozen(LANE_META.mascot)).toBe(true)
    expect(isValidTotals(BASE_TOTALS)).toBe(true)

    // Mismatched total !== input + output
    expect(
      isValidTotals({
        ...BASE_TOTALS,
        lanes: {
          ...BASE_TOTALS.lanes,
          mascot: { ...BASE_TOTALS.lanes.mascot, tokens: { input: 12, output: 8, reasoning: 2, cached: 4, total: 999 } },
        },
      }),
    ).toBe(false)

    // Chronologically inverted first > last
    expect(
      isValidTotals({
        ...BASE_TOTALS,
        lanes: {
          ...BASE_TOTALS.lanes,
          mascot: {
            ...BASE_TOTALS.lanes.mascot,
            first: '2026-12-27T10:00:00Z',
            last: '2026-12-27T08:00:00Z',
          },
        },
      }),
    ).toBe(false)

    // Zero calls with non-zero tokens or timestamps
    expect(
      isValidTotals({
        ...BASE_TOTALS,
        lanes: {
          ...BASE_TOTALS.lanes,
          brain: { calls: 0, tokens: { input: 1, output: 1, reasoning: 0, cached: 0, total: 2 } },
        },
      }),
    ).toBe(false)

    // Invisible-filler or ASCII-control source keys
    expect(
      isValidTotals({
        ...BASE_TOTALS,
        sources: { '\u3164': { calls: 1, tokens: zeroTokens() } },
      }),
    ).toBe(false)
    expect(
      isValidTotals({
        ...BASE_TOTALS,
        sources: { 'reply\u0000': { calls: 1, tokens: zeroTokens() } },
      }),
    ).toBe(false)
  })

  it('rejects explicit unavailable source payloads and invisible identifiers in loadTotals and loadLedger', async () => {
    process.env.MIND_API_URL = 'https://bot.example.com'

    vi.stubGlobal(
      'fetch',
      vi.fn(async () =>
        Response.json({
          source: 'unavailable',
          generatedAt: '2026-12-27T09:00:00Z',
          totals: BASE_TOTALS,
          entries: [],
        }),
      ),
    )
    expect((await loadTotals()).source).toBe('unavailable')
    expect((await loadLedger()).source).toBe('unavailable')

    vi.stubGlobal(
      'fetch',
      vi.fn(async () =>
        Response.json({
          generatedAt: '2026-12-27T09:00:00Z',
          totals: BASE_TOTALS,
          entries: [
            {
              id: '\u200b',
              at: '2026-12-27T08:30:00Z',
              lane: 'mascot',
              source: 'reply',
              model: 'smollm2',
              tokens: zeroTokens(),
            },
          ],
        }),
      ),
    )
    expect((await loadLedger()).source).toBe('unavailable')
  })
})
