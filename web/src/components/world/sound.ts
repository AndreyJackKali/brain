const PAD_NOTES = [262, 294, 330, 392, 440] as const

/** A very small synth. Nothing is loaded, and nothing plays until someone has clicked. */
export function createSound() {
  let context: AudioContext | null = null
  let muted = false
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
      const o = context.createOscillator()
      const g = context.createGain()
      o.type = type
      o.frequency.value = hz
      g.gain.setValueAtTime(0, t)
      g.gain.linearRampToValueAtTime(gain, t + 0.012)
      g.gain.exponentialRampToValueAtTime(0.0001, t + seconds)
      o.connect(g).connect(context.destination)
      o.onended = () => {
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
        if (!context || context.state === 'closed') context = new AudioContext()
        void Promise.resolve(context.resume()).catch(() => {})
      } catch {
        context = null
      }
    },
    mute(on: boolean) { muted = Boolean(on) },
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
