export type SoundCueId = 'pad' | 'spark' | 'win' | 'wrong' | 'thud' | 'tear'

export type SynthWave = 'sine' | 'triangle' | 'sawtooth'

export interface CueVoice {
  hz: number
  seconds: number
  wave: SynthWave
  gain: number
  delay: number
}

export interface SoundCueSpec {
  id: SoundCueId
  voices: readonly CueVoice[]
  totalSeconds: number
}

export const JAM_PAD_FREQUENCIES = Object.freeze([262, 294, 330, 392, 440] as const)
export const ENVELOPE_STOP_TAIL_SECONDS = 0.02

const RAW_CUES: readonly { id: SoundCueId; voices: readonly CueVoice[] }[] = [
  { id: 'pad', voices: [{ hz: 262, seconds: 0.5, wave: 'triangle', gain: 0.2, delay: 0 }] },
  {
    id: 'spark',
    voices: [
      { hz: 880, seconds: 0.12, wave: 'sine', gain: 0.08, delay: 0 },
      { hz: 1320, seconds: 0.18, wave: 'sine', gain: 0.07, delay: 0.05 },
    ],
  },
  {
    id: 'win',
    voices: [523, 659, 784, 1047].map((hz, i) => ({
      hz,
      seconds: 0.3,
      wave: 'triangle' as const,
      gain: 0.13,
      delay: Number((i * 0.09).toFixed(4)),
    })),
  },
  {
    id: 'wrong',
    voices: [
      { hz: 150, seconds: 0.35, wave: 'sawtooth', gain: 0.07, delay: 0 },
      { hz: 142, seconds: 0.35, wave: 'sawtooth', gain: 0.07, delay: 0 },
    ],
  },
  { id: 'thud', voices: [{ hz: 110, seconds: 0.14, wave: 'sine', gain: 0.25, delay: 0 }] },
  {
    id: 'tear',
    voices: [220, 233, 330, 349].map((hz, i) => ({
      hz,
      seconds: 1.1,
      wave: 'sawtooth' as const,
      gain: 0.035,
      delay: Number((i * 0.06).toFixed(4)),
    })),
  },
]

export const SOUND_CUE_BY_ID: Readonly<Record<SoundCueId, SoundCueSpec>> = (() => {
  const map = Object.create(null) as Record<SoundCueId, SoundCueSpec>
  for (const cue of RAW_CUES) {
    const frozenVoices = Object.freeze(cue.voices.map((v) => Object.freeze({ ...v })))
    const totalSeconds = Math.max(
      ...frozenVoices.map((v) => Number((v.delay + v.seconds + ENVELOPE_STOP_TAIL_SECONDS).toFixed(4))),
    )
    map[cue.id] = Object.freeze({
      id: cue.id,
      voices: frozenVoices,
      totalSeconds,
    })
  }
  return Object.freeze(map)
})()

export function lookupSoundCue(id: string): SoundCueSpec | null {
  if (typeof id !== 'string' || !Object.hasOwn(SOUND_CUE_BY_ID, id)) return null
  return SOUND_CUE_BY_ID[id as SoundCueId]
}

export function lookupJamPadFrequency(padIndex: number): number | null {
  if (!Number.isInteger(padIndex) || padIndex < 0 || padIndex >= JAM_PAD_FREQUENCIES.length) {
    return null
  }
  return JAM_PAD_FREQUENCIES[padIndex]
}

export function intervalInCents(fromHz: number, toHz: number): number | null {
  if (!Number.isFinite(fromHz) || !Number.isFinite(toHz) || fromHz <= 0 || toHz <= 0) {
    return null
  }
  return 1200 * Math.log2(toHz / fromHz)
}

export function summarizeJamScaleIntervals() {
  const stepCents: number[] = []
  for (let i = 1; i < JAM_PAD_FREQUENCIES.length; i++) {
    stepCents.push(1200 * Math.log2(JAM_PAD_FREQUENCIES[i] / JAM_PAD_FREQUENCIES[i - 1]))
  }
  return Object.freeze({
    padCount: JAM_PAD_FREQUENCIES.length,
    lowestHz: JAM_PAD_FREQUENCIES[0],
    highestHz: JAM_PAD_FREQUENCIES[JAM_PAD_FREQUENCIES.length - 1],
    spanCents: 1200 * Math.log2(JAM_PAD_FREQUENCIES[JAM_PAD_FREQUENCIES.length - 1] / JAM_PAD_FREQUENCIES[0]),
    strictlyAscending: stepCents.every((c) => c > 150),
    stepCents: Object.freeze(stepCents),
  })
}
