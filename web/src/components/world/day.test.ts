import { readFileSync } from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'
import { TOPICS } from './about'
import { BEAT, DUTIES, ROUNDS, shiftAt, slotAt, SLOTS, slotStart, TURN_SECONDS, type DutyId } from './day'
import { byId, canStand, groundAt, platformAt } from './layout'
import { findPath } from './paths'
import { HANDS, INSTALLED } from './skills'

/** A moment on a Tuesday, India time. */
const ist = (time: string) => Date.parse(`2026-12-22T${time}:00+05:30`)
const spot = (id: DutyId): [number, number] => [byId[DUTIES[id].on].x + DUTIES[id].x, byId[DUTIES[id].on].z + DUTIES[id].z]

describe('my day', () => {
  it('does the booked jobs at their own times', () => {
    expect(shiftAt(ist('02:10')).id).toBe('dream')
    expect(slotAt(ist('02:35'))?.job).toBe('receipts')
    expect(slotAt(ist('03:00'))?.job).toBe('evolve')
    expect(slotAt(ist('18:35'))?.job).toBe('gm')
    // 03:30 and 15:30 UTC are nine in the morning and nine at night there.
    expect(slotAt(ist('09:05'))?.job).toBe('mind')
    expect(slotAt(ist('21:05'))?.job).toBe('mind')
    expect(slotAt(ist('05:00'))).toBeNull()
  })

  it('works across midnight UTC', () => {
    const last = SLOTS.reduce((a, b) => (slotStart(a) > slotStart(b) ? a : b))
    const start = Date.UTC(2026, 11, 22, 0, slotStart(last))
    expect(slotAt(start)?.at).toBe(last.at)
    expect(slotAt(start + last.lasts * 60000)?.at).not.toBe(last.at)
  })

  it('keeps up the checks while a booked job runs, except when asleep', () => {
    const during = (from: string, minutes: number) => new Set(Array.from({ length: minutes * 2 }, (_, i) => shiftAt(ist(from) + i * 30000).id))
    expect(during('02:50', 30).size).toBeGreaterThan(3)
    expect([...during('02:50', 30)]).toContain('evolve')
    expect([...during('02:00', 30)]).toEqual(['dream'])
  })

  it('gets round everything in a couple of days: every duty, and every tool installed', () => {
    const duties = new Set<string>()
    const tools = new Set<string>()
    for (let t = ist('00:00'); t < ist('00:00') + 3 * 86400000; t += TURN_SECONDS * 1000) {
      const s = shiftAt(t)
      duties.add(s.id)
      if (s.id === 'skills') tools.add(s.screen[0])
      expect(s.doing).toBeTruthy()
    }
    expect([...duties].sort()).toEqual(Object.keys(DUTIES).sort())
    expect(tools.size).toBe(INSTALLED.length)
    // Or a booked hour would keep skipping the same checks.
    expect(BEAT.length % 3).not.toBe(0)
  })

  it('has a use for every hand, once', () => {
    const used = Object.values(DUTIES).flatMap((d) => d.hands)
    expect([...used].sort()).toEqual(Object.keys(HANDS).sort())
  })

  it('has something to think and to say at every job', () => {
    for (const d of Object.values(DUTIES)) expect(d.thoughts.length && d.say.length).toBeTruthy()
    for (const r of ROUNDS) expect(DUTIES[r.duty]).toBeTruthy()
  })

  it('handles negative and non-finite timestamps without crashing or negative modulo drift', () => {
    const preEpoch = Date.parse('1969-12-31T20:40:00Z') // 02:10 IST -> dream
    expect(slotAt(preEpoch)?.duty).toBe('dream')
    expect(shiftAt(preEpoch).id).toBe('dream')
    for (let i = 1; i <= BEAT.length * 2; i++) {
      const s = shiftAt(-i * TURN_SECONDS * 1000)
      expect(DUTIES[s.id]).toBeTruthy()
      expect(s.doing).toBeTruthy()
    }
    expect(slotAt(Number.NaN)).toBeNull()
    expect(slotAt(Number.POSITIVE_INFINITY)).toBeNull()
    expect(DUTIES[shiftAt(Number.NaN).id]).toBeTruthy()
    expect(DUTIES[shiftAt(Number.NEGATIVE_INFINITY).id]).toBeTruthy()
  })
})

describe('getting to work', () => {
  const walk = (from: [number, number], to: [number, number], name: string) => {
    const path = findPath(from, to)
    expect(path.length, name).toBeGreaterThan(0)
    expect(path.at(-1), name).toEqual(to)
    let [x, z] = from
    for (const [nx, nz] of path) {
      const n = Math.ceil(Math.hypot(nx - x, nz - z) / 0.1)
      for (let i = 0; i <= n; i++) {
        const [a, b] = [x + ((nx - x) * i) / (n || 1), z + ((nz - z) * i) / (n || 1)]
        expect(groundAt(a, b), name).not.toBeNull()
        expect(canStand(a, b, 0.4), `${name} at ${a},${b}`).toBe(true)
      }
      ;[x, z] = [nx, nz]
    }
  }

  it('stands somewhere real, on the right terrace', () => {
    for (const id of Object.keys(DUTIES) as DutyId[]) {
      const [x, z] = spot(id)
      expect(canStand(x, z, 0.5), id).toBe(true)
      expect(platformAt(x, z)?.id, id).toBe(DUTIES[id].on)
      // Not on top of a question mark.
      for (const t of TOPICS) expect(Math.hypot(byId[t.on].x + t.x - x, byId[t.on].z + t.z - z), `${id} ${t.id}`).toBeGreaterThan(1.1)
    }
  })

  it('walks from each job to the next without touching a wall or the void', () => {
    const ids = Object.keys(DUTIES) as DutyId[]
    ids.forEach((id, i) => walk(spot(id), spot(ids[(i + 1) % ids.length]), `${id} -> ${ids[(i + 1) % ids.length]}`))
    walk([2.7, 6.4], spot('dream'), 'hello -> bed')
  })

  it('says so when there is no way', () => expect(findPath([0, 6], [200, 200])).toEqual([]))
})

// `npm run check-brain`: see about.test.tsx.
describe.skipIf(!process.env.CHECK_BRAIN)('against the schedule as it is now', () => {
  const root = path.resolve(__dirname, '../../../..')
  const jobs = new Map(['brain/cron.toml', 'evals/cron.pinned.toml'].flatMap((f) =>
    readFileSync(path.join(root, f), 'utf8').split(/^\[jobs\./m).slice(1).map((block): [string, string] => {
      const live = block.split('\n').filter((l) => !l.startsWith('#')).join('\n')
      return [block.slice(0, block.indexOf(']')), live]
    })))
  const field = (job: string, name: string) => new RegExp(`^${name}\\s*=\\s*"([^"]*)"`, 'm').exec(jobs.get(job) ?? '')?.[1]
  const on = (job: string) => jobs.has(job) && !/^enabled\s*=\s*false/m.test(jobs.get(job)!)

  it('has every booked job at its real time', () => {
    for (const s of SLOTS) {
      expect(on(s.job), s.job).toBe(true)
      const [minute, hours] = field(s.job, 'schedule')!.split(' ')
      expect(hours.split(',').map((h) => `${h.padStart(2, '0')}:${minute.padStart(2, '0')}`), s.job).toContain(s.at)
      expect(field(s.job, 'tz') === 'Asia/Kolkata' ? 'IST' : 'UTC', s.job).toBe(s.tz)
    }
  })

  it('has every round as often as it really runs', () => {
    for (const r of ROUNDS) {
      expect(on(r.job), r.job).toBe(true)
      const minute = field(r.job, 'schedule')!.split(' ')[0]
      expect(minute.includes('/') ? `${minute.split('/')[1]} min` : 'hour', r.job).toBe(r.every)
    }
  })
})
