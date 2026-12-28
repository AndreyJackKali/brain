import { afterEach, describe, expect, it, vi } from 'vitest'
import { createSound } from './sound'

class WebkitFakeAudioContext {
  state: AudioContextState = 'running'
  currentTime = 3
  destination = {}
  resumeCalls = 0
  oscillators: {
    stoppedAt: number[]
    disconnected: boolean
    onended: (() => void) | null
  }[] = []
  gains: {
    cancelledAt: number[]
    disconnected: boolean
  }[] = []

  createOscillator() {
    const osc = {
      type: 'sine' as OscillatorType,
      frequency: { value: 440 },
      stoppedAt: [] as number[],
      disconnected: false,
      onended: null as (() => void) | null,
      connect<T>(target: T) { return target },
      disconnect() { this.disconnected = true },
      start: vi.fn(),
      stop(when = 0) { this.stoppedAt.push(when) },
    }
    this.oscillators.push(osc)
    return osc
  }

  createGain() {
    const cancelledAt: number[] = []
    const node = {
      cancelledAt,
      disconnected: false,
      gain: {
        setValueAtTime: vi.fn(),
        linearRampToValueAtTime: vi.fn(),
        exponentialRampToValueAtTime: vi.fn(),
        cancelScheduledValues(when: number) { cancelledAt.push(when) },
      },
      connect<T>(target: T) { return target },
      disconnect() { this.disconnected = true },
    }
    this.gains.push(node)
    return node
  }

  resume() {
    this.resumeCalls += 1
    return Promise.resolve()
  }

  close() {
    this.state = 'closed'
    return Promise.resolve()
  }
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('createSound webkitAudioContext fallback, mute voice cutoff, and running resume skip', () => {
  it('falls back to webkitAudioContext when AudioContext is unavailable and skips redundant resume() on already-running context', () => {
    const instances: WebkitFakeAudioContext[] = []
    vi.stubGlobal('AudioContext', undefined)
    vi.stubGlobal('webkitAudioContext', class extends WebkitFakeAudioContext {
      constructor() { super(); instances.push(this) }
    })

    const sound = createSound()
    sound.start()
    expect(instances).toHaveLength(1)
    expect(instances[0].resumeCalls).toBe(1)

    // Subsequent gesture events while already running must not spam context.resume().
    sound.start()
    sound.start()
    expect(instances[0].resumeCalls).toBe(1)

    sound.thud()
    expect(instances[0].oscillators).toHaveLength(1)
  })

  it('immediately stops and disconnects active and delayed voices when mute(true) is called', () => {
    const instances: WebkitFakeAudioContext[] = []
    vi.stubGlobal('AudioContext', class extends WebkitFakeAudioContext {
      constructor() { super(); instances.push(this) }
    })

    const sound = createSound()
    sound.start()
    sound.win()
    expect(instances[0].oscillators).toHaveLength(4)

    // Before mute(true), each oscillator only has its initial scheduled end stop.
    for (const osc of instances[0].oscillators) {
      expect(osc.stoppedAt).toHaveLength(1)
      expect(osc.disconnected).toBe(false)
    }

    sound.mute(true)
    for (const osc of instances[0].oscillators) {
      expect(osc.stoppedAt).toContain(instances[0].currentTime)
      expect(osc.disconnected).toBe(true)
    }
    for (const g of instances[0].gains) {
      expect(g.cancelledAt).toContain(instances[0].currentTime)
      expect(g.disconnected).toBe(true)
    }
  })
})
