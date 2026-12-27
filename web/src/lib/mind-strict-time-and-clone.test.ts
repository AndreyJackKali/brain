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

const BASE_REFLECTION = {
  id: 'turn-1',
  at: '2026-12-27T08:00:00Z',
  trigger: 'mention' as const,
  incoming: 'line one\nline two',
  tone: 'friendly' as const,
  recalled: ['prior context'],
  tools: [{ name: 'stats', result: 'ok\tdone' }],
  thinking: 'greet back\ncalmly',
  said: 'hi.',
  declined: ['snark'],
  outcome: 'posted' as const,
}

describe('loadMind strict RFC-3339 hour/offset bounds, duplicate-id rejection, and defensive cloning', () => {
  it('rejects T24:00:00Z rollover timestamps, duplicate reflection IDs, and NUL or ANSI escape characters in prose', async () => {
    process.env.MIND_API_URL = 'https://bot.example.com'
    for (const bad of [
      { generatedAt: '2026-12-27T24:00:00Z', status: BASE_STATUS, reflections: [] },
      { generatedAt: '2026-12-27T08:00:00Z', status: BASE_STATUS, reflections: [{ ...BASE_REFLECTION, at: '2026-12-27T24:00:00Z' }] },
      {
        generatedAt: '2026-12-27T08:00:00Z',
        status: BASE_STATUS,
        reflections: [BASE_REFLECTION, { ...BASE_REFLECTION, said: 'duplicate id' }],
      },
      { generatedAt: '2026-12-27T08:00:00Z', status: BASE_STATUS, reflections: [{ ...BASE_REFLECTION, said: 'bad\u001b[31mansi' }] },
      { generatedAt: '2026-12-27T08:00:00Z', status: BASE_STATUS, reflections: [{ ...BASE_REFLECTION, incoming: 'nul\u0000byte' }] },
      { generatedAt: '2026-12-27T08:00:00Z', status: BASE_STATUS, reflections: [{ ...BASE_REFLECTION, recalled: ['ok', 'bad\u007f'] }] },
      {
        generatedAt: '2026-12-27T08:00:00Z',
        status: BASE_STATUS,
        reflections: [{ ...BASE_REFLECTION, tools: [{ name: 'stats', result: 'csi\u009binjection' }] }],
      },
      { generatedAt: '2026-12-27T08:00:00Z', status: BASE_STATUS, reflections: [{ ...BASE_REFLECTION, outcomeNote: 'bel\u0007' }] },
    ]) {
      vi.stubGlobal('fetch', vi.fn(async () => Response.json(bad)))
      const feed = await loadMind()
      expect(feed.source).toBe('unavailable')
    }
  })

  it('preserves newlines and tabs in prose while stripping unknown extra keys and isolating nested arrays', async () => {
    process.env.MIND_API_URL = 'https://bot.example.com'
    const rawReflection = { ...BASE_REFLECTION, extraSecret: 'drop-me' }
    const rawPayload = {
      generatedAt: '2026-12-27T08:00:00+05:30',
      status: { ...BASE_STATUS, extraKey: 'drop-me' },
      reflections: [rawReflection],
      unexpectedTopLevel: true,
    }
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, json: async () => rawPayload })))

    const feed = await loadMind()
    expect(feed.source).toBe('live')
    expect('unexpectedTopLevel' in feed).toBe(false)
    expect('extraKey' in feed.status).toBe(false)
    expect('extraSecret' in feed.reflections[0]).toBe(false)

    feed.reflections[0].recalled.push('mutated')
    feed.reflections[0].tools[0].result = 'mutated'
    feed.status.queue.pending = 999
    expect(rawReflection.recalled).toEqual(['prior context'])
    expect(rawReflection.tools[0].result).toBe('ok\tdone')
    expect(rawPayload.status.queue.pending).toBe(0)
  })
})
