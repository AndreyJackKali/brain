import { describe, expect, it } from 'vitest'
import type { PlatformId } from './layout'
import {
  CAST_THOUGHTS,
  CHATTER,
  find,
  FIXTURES,
  LINES,
  MAKER,
  NAMES,
  PIXEL,
  PLACE_THOUGHTS,
  pixel,
  START,
  TEARS,
  TEENY_THOUGHTS,
  THOUGHTS,
  thought,
  type Progress,
} from './story'

describe('story deep-frozen catalogs, safe-integer pick bounds, and string key guards', () => {
  it('deep-freezes START, TEARS, FIXTURES, and dialogue catalogs against runtime mutation', () => {
    for (const frozenObj of [
      START,
      START.found,
      TEARS,
      TEARS[0],
      CHATTER,
      CHATTER[0],
      THOUGHTS,
      THOUGHTS[0],
      PLACE_THOUGHTS,
      PLACE_THOUGHTS.play,
      TEENY_THOUGHTS,
      CAST_THOUGHTS,
      CAST_THOUGHTS.patch,
      MAKER,
      MAKER.before,
      MAKER.after,
      PIXEL,
      FIXTURES,
      FIXTURES[0],
      FIXTURES[0].lines,
      NAMES,
      LINES,
    ]) {
      expect(Object.isFrozen(frozenObj)).toBe(true)
    }
    expect(() => START.found.push('blueprint')).toThrow(TypeError)
  })

  it('normalizes unsafe-integer pick magnitudes to index 0 and blocks array-to-key coercion in thought and find', () => {
    expect(pixel(1e25)).toBe(PIXEL[0])
    expect(pixel(-1e25)).toBe(PIXEL[0])

    // ['play'] coerces to 'play' under Object.hasOwn without a typeof place === 'string' guard.
    expect(THOUGHTS[0]).toContain(thought(['play'] as unknown as PlatformId, 0, 0))
    expect(find(['not-an-object'] as unknown as Progress, ['blueprint'] as unknown as string)).toEqual({ found: [] })
  })
})
