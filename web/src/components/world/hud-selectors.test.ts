import { describe, expect, it } from 'vitest'
import { TODO } from './activities'
import { TOPICS } from './about'
import { FIRST_HUD } from './game'
import { NEEDED, WARDENS_WAKE } from './story'
import { lookupPhaseDescriptor, PHASE_BY_ID, summarizeHudCompletion } from './hud-selectors'

describe('hud-selectors', () => {
  it('exposes a frozen null-prototype phase catalog safe against prototype keys', () => {
    expect(Object.getPrototypeOf(PHASE_BY_ID)).toBeNull()
    expect(Object.isFrozen(PHASE_BY_ID)).toBe(true)
    expect(lookupPhaseDescriptor('__proto__')).toBeNull()
    expect(lookupPhaseDescriptor('constructor')).toBeNull()
    expect(lookupPhaseDescriptor('play')).toEqual({
      id: 'play',
      interactiveWorld: true,
      hudVisible: true,
      allowsCameraOrbitWhenUnblocked: true,
    })
    expect(lookupPhaseDescriptor('title')?.interactiveWorld).toBe(false)
  })

  it('summarizes initial HUD and clamps out-of-range tear and duplicate progress counts', () => {
    const initial = summarizeHudCompletion(FIRST_HUD)
    expect(initial.tearsFound).toBe(0)
    expect(initial.wardensAlerted).toBe(false)
    expect(initial.gateUnlocked).toBe(false)
    expect(initial.overallCompletionRatio).toBe(0)

    const mid = summarizeHudCompletion({
      ...FIRST_HUD,
      phase: 'play',
      found: WARDENS_WAKE,
      done: ['jam', 'jam', 'hat'],
      seen: ['me', 'rules', 'me'],
    })
    expect(mid.tearsFound).toBe(WARDENS_WAKE)
    expect(mid.wardensAlerted).toBe(true)
    expect(mid.gateUnlocked).toBe(false)
    expect(mid.todosDone).toBe(2)
    expect(mid.topicsSeen).toBe(2)
    expect(mid.overallCompletionRatio).toBeCloseTo(
      (WARDENS_WAKE + 2 + 2) / (NEEDED + TODO.length + TOPICS.length),
      8,
    )

    const full = summarizeHudCompletion({
      ...FIRST_HUD,
      phase: 'leaving',
      found: NEEDED + 9,
      done: TODO.map((t) => t.id),
      seen: TOPICS.map((t) => t.id),
    })
    expect(full.tearsFound).toBe(NEEDED)
    expect(full.gateUnlocked).toBe(true)
    expect(full.awakeningRatio).toBe(1)
    expect(full.overallCompletionRatio).toBe(1)
  })
})
