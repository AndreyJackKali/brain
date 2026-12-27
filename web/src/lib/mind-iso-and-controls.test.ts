import { afterEach, describe, expect, it, vi } from 'vitest'
import { loadMind } from './mind'

const savedApi = process.env.MIND_API_URL

afterEach(() => {
  vi.unstubAllGlobals()
  if (savedApi === undefined) delete process.env.MIND_API_URL
  else process.env.MIND_API_URL = savedApi
})

const BASE_STATUS = {
  mode: 'langgraph' as const,
  dryRun: false,
  model: 'claude-sonnet',
  queue: { pending: 0, done: 1, failed: 0 },
}

const VALID_REFLECTION = {
  id: 'turn-1',
  at: '2026-12-27T08:00:00Z',
  trigger: 'mention' as const,
  incoming: 'hello',
  tone: 'friendly' as const,
  recalled: [],
  tools: [{ name: 'stats', result: 'ok' }],
  thinking: 'greet back',
  said: 'hi.',
  declined: [],
  outcome: 'posted' as const,
}

describe('loadMind strict ISO timestamps and control-character guards', () => {
  it('rejects loose V8 Date.parse strings, impossible calendar dates, and blank or control-char ids/models/tool names', async () => {
    process.env.MIND_API_URL = 'https://bot.example.com'
    for (const bad of [
      { generatedAt: 'hello 1', status: BASE_STATUS, reflections: [] },
      { generatedAt: '2026-02-31T10:00:00Z', status: BASE_STATUS, reflections: [] },
      { generatedAt: '2026-12-27', status: BASE_STATUS, reflections: [] },
      { generatedAt: '2026-12-27T08:00:00Z', status: { ...BASE_STATUS, model: 'bad\u0000model' }, reflections: [] },
      { generatedAt: '2026-12-27T08:00:00Z', status: BASE_STATUS, reflections: [{ ...VALID_REFLECTION, id: '   ' }] },
      { generatedAt: '2026-12-27T08:00:00Z', status: BASE_STATUS, reflections: [{ ...VALID_REFLECTION, id: 'id\n1' }] },
      { generatedAt: '2026-12-27T08:00:00Z', status: BASE_STATUS, reflections: [{ ...VALID_REFLECTION, at: 'foo 2026' }] },
      { generatedAt: '2026-12-27T08:00:00Z', status: BASE_STATUS, reflections: [{ ...VALID_REFLECTION, at: '2026-02-29T00:00:00Z' }] },
      {
        generatedAt: '2026-12-27T08:00:00Z',
        status: BASE_STATUS,
        reflections: [{ ...VALID_REFLECTION, tools: [{ name: 'stats\u0007', result: 'ok' }] }],
      },
    ]) {
      vi.stubGlobal('fetch', vi.fn(async () => Response.json(bad)))
      const feed = await loadMind()
      expect(feed.source).toBe('unavailable')
    }
  })
})
