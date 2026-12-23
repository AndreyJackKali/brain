import { afterEach, describe, expect, it, vi } from 'vitest'
import { createSound } from './sound'

class FakeAudioContext {
  state: AudioContextState = 'running'
  currentTime = 1
  destination = {}
  oscillators: { type: OscillatorType; frequency: { value: number }; started: number[]; stopped: number[] }[] = []
  resumeBehavior: () => Promise<void> = () => Promise.resolve()
  closeBehavior: () => Promise<void> = () => Promise.resolve()

  createOscillator() {
    if (this.state === 'closed') throw new Error('InvalidStateError: context is closed')
    const osc = {
      type: 'sine' as OscillatorType,
      frequency: { value: 440 },
      started: [] as number[],
      stopped: [] as number[],
      connect<T>(target: T) { return target },
      start(t: number) { this.started.push(t) },
      stop(t: number) { this.stopped.push(t) },
    }
    this.oscillators.push(osc)
    return osc
  }

  createGain() {
    return {
      gain: {
        setValueAtTime: vi.fn(),
        linearRampToValueAtTime: vi.fn(),
        exponentialRampToValueAtTime: vi.fn(),
      },
      connect<T>(target: T) { return target },
    }
  }

  resume() { return this.resumeBehavior() }
  close() {
    this.state = 'closed'
    return this.closeBehavior()
  }
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('createSound', () => {
  it('ignores out-of-range or non-integer pad indices instead of starting an oscillator with undefined frequency', () => {
    const instances: FakeAudioContext[] = []
    vi.stubGlobal('AudioContext', class extends FakeAudioContext {
      constructor() { super(); instances.push(this) }
    })

    const sound = createSound()
    sound.start()
    sound.pad(-1)
    sound.pad(5)
    sound.pad(1.5)
    sound.pad(NaN)
    expect(instances[0].oscillators).toHaveLength(0)

    sound.pad(2)
    expect(instances[0].oscillators).toHaveLength(1)
    expect(instances[0].oscillators[0].frequency.value).toBe(330)
  })

  it('catches rejected resume and close promises without unhandled rejections', async () => {
    const unhandled: unknown[] = []
    const onUnhandled = (reason: unknown) => { unhandled.push(reason) }
    process.on('unhandledRejection', onUnhandled)
    try {
      vi.stubGlobal('AudioContext', class extends FakeAudioContext {
        constructor() {
          super()
          this.resumeBehavior = () => Promise.reject(new Error('autoplay blocked'))
          this.closeBehavior = () => Promise.reject(new Error('already closed'))
        }
      })

      const sound = createSound()
      sound.start()
      sound.close()
      await new Promise((resolve) => setTimeout(resolve, 10))
      expect(unhandled).toEqual([])
    } finally {
      process.off('unhandledRejection', onUnhandled)
    }
  })

  it('skips notes on an externally closed context and recreates it on start', () => {
    const instances: FakeAudioContext[] = []
    vi.stubGlobal('AudioContext', class extends FakeAudioContext {
      constructor() { super(); instances.push(this) }
    })

    const sound = createSound()
    sound.start()
    instances[0].state = 'closed'

    expect(() => sound.thud()).not.toThrow()
    expect(instances[0].oscillators).toHaveLength(0)

    sound.start()
    expect(instances).toHaveLength(2)
    sound.thud()
    expect(instances[1].oscillators).toHaveLength(1)
  })
})
