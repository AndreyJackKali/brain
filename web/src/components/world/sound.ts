const PAD_NOTES = Object.freeze([262, 294, 330, 392, 440] as const)

type WebkitWindow = typeof globalThis & { webkitAudioContext?: typeof AudioContext }

/** A very small synth. Nothing is loaded, and nothing plays until someone has clicked. */
export function createSound() {
  let context: AudioContext | null = null
  let muted = false
  const active = new Set<{ osc: OscillatorNode; gain: GainNode }>()

  const stopActive = () => {
    const now = context?.currentTime ?? 0
    for (const voice of active) {
      try { voice.gain.gain.cancelScheduledValues?.(now) } catch {}
      try { voice.gain.gain.setValueAtTime(0, now) } catch {}
      try { voice.osc.stop(now) } catch {}
      try { voice.osc.disconnect() } catch {}
      try { voice.gain.disconnect() } catch {}
    }
    active.clear()
  }

  const note = (hz: number, seconds = 0.25, type: OscillatorType = 'triangle', gain = 0.12, delay = 0) => {
    if (
      !context ||
      context.state !== 'running' ||
      muted ||
      !Number.isFinite(hz) ||
      hz <= 0 ||
      !Number.isFinite(seconds) ||
      seconds <= 0 ||
      !Number.isFinite(gain) ||
      gain <= 0 ||
      !Number.isFinite(delay) ||
      delay < 0
    ) return
    try {
      const t = context.currentTime + delay
      const attack = Math.min(0.012, seconds * 0.5)
      const floor = Math.min(0.0001, gain * 0.5)
      const o = context.createOscillator()
      const g = context.createGain()
      o.type = type
      o.frequency.value = hz
      g.gain.setValueAtTime(0, t)
      g.gain.linearRampToValueAtTime(gain, t + attack)
      g.gain.exponentialRampToValueAtTime(floor, t + seconds)
      o.connect(g).connect(context.destination)
      const voice = { osc: o, gain: g }
      active.add(voice)
      o.onended = () => {
        active.delete(voice)
        try { o.disconnect() } catch {}
        try { g.disconnect() } catch {}
      }
      o.start(t)
      o.stop(t + seconds + 0.02)
    } catch {
      // Ignore transient Web Audio state races during tab teardown.
    }
  }
  return {
    /** Call from a click or a key press, or the browser won't allow it. */
    start() {
      try {
        const Ctor = globalThis.AudioContext ?? (globalThis as WebkitWindow).webkitAudioContext
        if (!Ctor) return
        const created = !context || context.state === 'closed'
        if (created) context = new Ctor()
        if (created || context!.state !== 'running') {
          void Promise.resolve(context!.resume()).catch(() => {})
        }
      } catch {
        context = null
      }
    },
    mute(on: boolean) {
      muted = Boolean(on)
      if (muted) stopActive()
    },
    /** The five JAM pads: a scale with no wrong neighbours. */
    pad: (i: number) => {
      if (!Number.isInteger(i) || i < 0 || i >= PAD_NOTES.length) return
      note(PAD_NOTES[i], 0.5, 'triangle', 0.2)
    },
    spark: () => { note(880, 0.12, 'sine', 0.08); note(1320, 0.18, 'sine', 0.07, 0.05) },
    win: () => [523, 659, 784, 1047].forEach((hz, i) => note(hz, 0.3, 'triangle', 0.13, i * 0.09)),
    wrong: () => { note(150, 0.35, 'sawtooth', 0.07); note(142, 0.35, 'sawtooth', 0.07) },
    thud: () => note(110, 0.14, 'sine', 0.25),
    tear: () => [220, 233, 330, 349].forEach((hz, i) => note(hz, 1.1, 'sawtooth', 0.035, i * 0.06)),
    close() {
      stopActive()
      const current = context
      context = null
      try {
        void Promise.resolve(current?.close()).catch(() => {})
      } catch {
        // Ignore synchronous errors from an already-closed context.
      }
    },
  }
}

export type Sound = ReturnType<typeof createSound>
