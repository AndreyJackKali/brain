import { describe, expect, it } from 'vitest'
import {
  ENVELOPE_STOP_TAIL_SECONDS,
  intervalInCents,
  JAM_PAD_FREQUENCIES,
  lookupJamPadFrequency,
  lookupSoundCue,
  SOUND_CUE_BY_ID,
  summarizeJamScaleIntervals,
} from './sound-catalog'

describe('sound-catalog', () => {
  it('exposes a frozen null-prototype synth cue catalog immune to prototype keys', () => {
    expect(Object.getPrototypeOf(SOUND_CUE_BY_ID)).toBeNull()
    expect(Object.isFrozen(SOUND_CUE_BY_ID)).toBe(true)
    expect(lookupSoundCue('__proto__')).toBeNull()
    expect(lookupSoundCue('constructor')).toBeNull()

    const win = lookupSoundCue('win')
    expect(win?.voices).toHaveLength(4)
    expect(win?.totalSeconds).toBeCloseTo(3 * 0.09 + 0.3 + ENVELOPE_STOP_TAIL_SECONDS, 4)

    const tear = lookupSoundCue('tear')
    expect(tear?.totalSeconds).toBeCloseTo(3 * 0.06 + 1.1 + ENVELOPE_STOP_TAIL_SECONDS, 4)
  })

  it('validates JAM pentatonic pad indices and acoustic intervals in cents', () => {
    expect(lookupJamPadFrequency(-1)).toBeNull()
    expect(lookupJamPadFrequency(5)).toBeNull()
    expect(lookupJamPadFrequency(1.5)).toBeNull()
    expect(lookupJamPadFrequency(0)).toBe(262)
    expect(lookupJamPadFrequency(4)).toBe(440)

    expect(intervalInCents(220, 440)).toBeCloseTo(1200, 8)
    expect(intervalInCents(0, 440)).toBeNull()
    expect(intervalInCents(Number.NaN, 440)).toBeNull()

    const scale = summarizeJamScaleIntervals()
    expect(scale.padCount).toBe(JAM_PAD_FREQUENCIES.length)
    expect(scale.strictlyAscending).toBe(true)
    expect(scale.stepCents).toHaveLength(JAM_PAD_FREQUENCIES.length - 1)
    expect(scale.spanCents).toBeGreaterThan(890)
    expect(scale.spanCents).toBeLessThan(910)
  })
})
