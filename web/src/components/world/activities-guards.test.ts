import { describe, expect, it } from 'vitest'
import { type HatId, jamNotes, kick, pickHat, pressPad, type Purse } from './activities'

describe('activities kick, jam, and pickHat safety guards', () => {
  it('refuses non-finite or negative inputs in kick without poisoning the ball with NaN', () => {
    for (const args of [
      [Number.NaN, 20, 0.5, 5],
      [10, Number.POSITIVE_INFINITY, 0.5, 5],
      [10, 20, Number.NaN, 5],
      [10, 20, -0.5, 5],
      [10, 20, 0.5, Number.NaN],
      [10, 20, 0.5, -2],
    ] as const) {
      const ball = { x: 10, z: 20, vx: 1, vz: -1 }
      expect(kick(ball, args[0], args[1], args[2], args[3])).toBe(false)
      expect(ball).toEqual({ x: 10, z: 20, vx: 1, vz: -1 })
    }
  })

  it('guards out-of-range jam rounds, completed tune indices, and invalid pad numbers', () => {
    expect(jamNotes({ tune: [0, 1, 2, 3, 4], round: 99, at: 0 })).toEqual([])
    expect(jamNotes({ tune: [0, 1, 2, 3, 4], round: -1, at: 0 })).toEqual([])

    const finished = { tune: [0, 1, 2, 3, 4], round: 2, at: 5 }
    expect(pressPad(finished, undefined as unknown as number)).toEqual({
      jam: { tune: [0, 1, 2, 3, 4], round: 2, at: 0 },
      result: 'wrong',
    })
    expect(pressPad({ tune: [0, 1, 2, 3, 4], round: 0, at: 0 }, 99).result).toBe('wrong')
    expect(pressPad({ tune: [0, 1, 2, 3, 4], round: 0, at: 0 }, -1).result).toBe('wrong')
  })

  it('rejects non-finite sparks and unknown hat ids in pickHat even if owned was corrupted', () => {
    const infPurse: Purse = { sparks: Number.POSITIVE_INFINITY, owned: [], wearing: null }
    expect(pickHat(infPurse, 'party')).toEqual(infPurse)

    const corruptOwned: Purse = { sparks: 20, owned: ['bogus' as HatId], wearing: null }
    expect(pickHat(corruptOwned, 'bogus' as HatId)).toEqual(corruptOwned)
  })
})
