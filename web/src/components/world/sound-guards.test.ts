import { afterEach, describe, expect, it, vi } from 'vitest'
import { createSound } from './sound'

class GuardAudioContext {
  state: AudioContextState = 'running'
  currentTime = 2
  destination = {}
  throwOnCreate = false
  oscillators: {
    onended: (() => void) | null
    disconnected: boolean
    gainDisconnected: () => boolean
  }[] = []
  gains: { disconnected: boolean }[] = []

  createOscillator() {
    if (this.throwOnCreate) throw new Error('InvalidStateError')
    const gainTracker = () => this.gains[idx]?.disconnected ?? false
    const idx = this.oscillators.length
    const osc = {
      type: 'sine' as OscillatorType,
      frequency: { value: 440 },
      onended: null as (() => void) | null,
      disconnected: false,
      gainDisconnected: gainTracker,
      connect<T>(target: T) { return target },
      disconnect() { this.disconnected = true },
      start: vi.fn(),
      stop: vi.fn(),
    }
    this.oscillators.push(osc)
    return osc
  }

  createGain() {
    const gainNode = {
      disconnected: false,
      gain: {
        setValueAtTime: vi.fn(),
        linearRampToValueAtTime: vi.fn(),
        exponentialRampToValueAtTime: vi.fn(),
      },
      connect<T>(target: T) { return target },
      disconnect() { this.disconnected = true },
    }
    this.gains.push(gainNode)
    return gainNode
  }

  resume() { return Promise.resolve() }
  close() { this.state = 'closed'; return Promise.resolve() }
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('createSound guards', () => {
  it('skips scheduling notes while AudioContext is suspended so oscillators do not pile up at frozen currentTime', () => {
    const instances: GuardAudioContext[] = []
    vi.stubGlobal('AudioContext', class extends GuardAudioContext {
      constructor() {
        super()
        this.state = 'suspended'
        instances.push(this)
      }
    })

    const sound = createSound()
    sound.start()
    sound.spark()
    sound.pad(0)
    sound.win()
    sound.thud()
    expect(instances[0].oscillators).toHaveLength(0)

    instances[0].state = 'running'
    sound.thud()
    expect(instances[0].oscillators).toHaveLength(1)
  })

  it('disconnects oscillator and gain nodes when playback ends and survives synchronous Web Audio errors', () => {
    const instances: GuardAudioContext[] = []
    vi.stubGlobal('AudioContext', class extends GuardAudioContext {
      constructor() { super(); instances.push(this) }
    })

    const sound = createSound()
    sound.start()
    sound.thud()
    expect(instances[0].oscillators).toHaveLength(1)
    const osc = instances[0].oscillators[0]
    expect(typeof osc.onended).toBe('function')

    osc.onended!()
    expect(osc.disconnected).toBe(true)
    expect(osc.gainDisconnected()).toBe(true)

    instances[0].throwOnCreate = true
    expect(() => sound.thud()).not.toThrow()
  })
})
