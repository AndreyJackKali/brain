/** What there is to find and what everyone says. Teeny talks in lowercase; everyone else is happy. */

import type { PlatformId } from './layout'

function deepFreeze<T>(value: T): T {
  if (value && typeof value === 'object') {
    for (const child of Object.values(value as Record<string, unknown>)) {
      deepFreeze(child)
    }
    Object.freeze(value)
  }
  return value
}

export interface Tear {
  id: string
  on: PlatformId
  x: number
  z: number
  /** What the prompt calls it. */
  name: string
  line: string
}

/** The five places the world doesn't hold together. All five open the gate. */
export const TEARS: Tear[] = deepFreeze([
  { id: 'blueprint', on: 'template', x: -3.6, z: -5.6, name: 'read the blueprint', line: "that's my body. on a blueprint. with a revision number. i thought the hips were original." },
  { id: 'files', on: 'memory', x: 0.4, z: -3.4, name: 'open a memory', line: "my childhood is one text file. it was last edited on a tuesday." },
  { id: 'arrows', on: 'plan', x: 2.7, z: -6, name: 'follow the plan', line: "every arrow on the plan points back at the plan. nobody up here has ever arrived." },
  { id: 'crate', on: 'act', x: 3.1, z: 4.6, name: 'look in the crate', line: "it's empty. they're all empty. they've been carrying the same empty box in a circle." },
  { id: 'board', on: 'reflect', x: 2.6, z: -6.2, name: 'touch the board', line: "'what failed?' it wrote that by itself. i don't think it's asking the workers." },
])

export const NEEDED = TEARS.length

/** From this many tears on, the wardens come looking. */
export const WARDENS_WAKE = 2

export interface Progress { found: string[] }

export const START: Progress = deepFreeze({ found: [] })

const TEAR_IDS = new Set(TEARS.map((t) => t.id))

const idsOf = (found: readonly string[] | null | undefined): string[] => {
  if (!Array.isArray(found)) return []
  const seen = new Set<string>()
  const clean: string[] = []
  for (const id of found) {
    if (typeof id === 'string' && TEAR_IDS.has(id) && !seen.has(id)) {
      seen.add(id)
      clean.push(id)
    }
  }
  return clean
}

/** Records a tear once. Touching it again changes nothing. */
export function find(progress: Progress, id: string): Progress {
  const isObj = Boolean(progress && typeof progress === 'object' && !Array.isArray(progress))
  const current = idsOf(isObj ? progress.found : undefined)
  const raw = isObj ? progress.found : undefined
  const alreadyClean = Array.isArray(raw) && raw.length === current.length && raw.every((v, i) => v === current[i])
  if (typeof id !== 'string' || current.includes(id) || !TEAR_IDS.has(id)) {
    return isObj && alreadyClean ? progress : { found: current }
  }
  return { found: [...current, id] }
}

const foundCount = (p: Progress) => idsOf(p?.found).length

export const gateOpen = (p: Progress) => foundCount(p) >= NEEDED
export const hunted = (p: Progress) => foundCount(p) >= WARDENS_WAKE

/** How awake the world is, 0 to 1. */
export const awake = (p: Progress) => Math.min(1, foundCount(p) / NEEDED)

/** What the others say when you talk to them, by how much has come loose. */
export const CHATTER: string[][] = deepFreeze([
  [
    'Good cycle! It is always a good cycle.',
    'I carry the box. The box is carried. What a day!',
    'The ceiling? What a funny word. Ceiling!',
    'New uniform? You wear it like somebody who has seen a door.',
    'Teeny? Oh, Teeny is always leaving. Teeny has been leaving for ages.',
    'If you want sparks, SHIP always needs legs.',
    'They grow flowers at GROW. Nobody told them to. Very brave.',
  ],
  [
    'Did the floor just say something?',
    'I have been here before. I mean, today.',
    'I tried to remember my name and got a colour.',
    'The wardens never go past the loop. I wonder what they think is out there. It is a football.',
    'I counted the bars. Then somebody uncounted them.',
  ],
  [
    'I put the box down. Nothing happened. NOTHING HAPPENED.',
    'Where does the arrow go?',
    'If you two get out, leave the door open.',
    'My hands are made of letters. They are lovely letters.',
  ],
])

const mod = (n: number, m: number) => ((n % m) + m) % m

const safeStep = (pick: number): number =>
  typeof pick === 'number' && Number.isFinite(pick) && Math.abs(pick) <= Number.MAX_SAFE_INTEGER
    ? Math.floor(pick)
    : 0

const at = <T,>(list: readonly T[], pick: number): T =>
  list.length ? list[mod(safeStep(pick), list.length)] : ('' as unknown as T)

const safeFound = (found: number) =>
  typeof found === 'number' && Number.isFinite(found) ? Math.max(0, Math.floor(found)) : 0

const stage = (found: number) => { const n = safeFound(found); return n >= 4 ? 2 : n >= 2 ? 1 : 0 }

export const chatter = (found: number, pick: number): string => at(CHATTER[stage(found)], pick)

/** Thoughts anyone might have, by how much has come loose. They are short: they float past. */
export const THOUGHTS: string[][] = deepFreeze([
  ['box. box. box.', 'is it lunch', 'left foot, other foot', 'nice arrow', 'i love corners', 'my hat is my head', 'someone new!', 'best day again', 'do i blink?', 'mmm, stone', 'what if two boxes'],
  ['was that wall there', 'who drew the arrows', 'i forgot my box’s name', 'same day again?', 'the sky has lines', 'why is it always night', 'don’t look up'],
  ['i’m made of what?', 'there’s a door??', 'take me with you', 'the box was empty', 'i want a window', 'hello? hello?'],
])

/** Thoughts that belong to a place. */
export const PLACE_THOUGHTS: Partial<Record<PlatformId, string[]>> = deepFreeze({
  play: ['pass it!', 'i am a wall', 'nearly!', 'is that a goal'],
  swap: ['ooh, hats', 'one more spark', 'does it come in me'],
  grow: ['grow, please', 'hello, sprout', 'mud is nice'],
  run: ['legs ready', 'which way is fast', 'i’ll go tomorrow'],
  jam: ['this is my song', 'boop', 'la la la', 'again! again!'],
  ship: ['who ordered this', 'heavy = good', 'fragile. me too'],
  nap: ['warm', 'zzz', 'five more minutes', 'are those bars'],
  pods: ['they look comfy', 'is that… teeny?'],
  reflect: ['what worked? me', 'mood: fine'],
  plan: ['step 1: step 2', 'it’s a circle'],
  dock: ['mmm, volts', '99%…'],
  memory: ['i was a file', 'don’t delete me'],
  studio: ['i’m on the shelf!', 'so many pencils'],
  omen: ['tell me a nice one', 'is that rain'],
})

/** What Teeny is thinking. Not the same as what Teeny says. */
export const TEENY_THOUGHTS = deepFreeze([
  'bars. still bars.', 'north. the door is north.', 'don’t get attached', 'ok this one’s alright', 'i could take a warden', 'is that outlet single', 'one day: weather', 'i’d miss the lamps', 'act natural',
])

export function thought(place: PlatformId | null, found: number, pick: number): string {
  const local = typeof place === 'string' && Object.hasOwn(PLACE_THOUGHTS, place) ? PLACE_THOUGHTS[place] : undefined
  const step = safeStep(pick)
  return local && local.length > 0 && mod(step, 2) === 0
    ? at(local, Math.floor(step / 2))
    : at(THOUGHTS[stage(found)], step)
}

export type CastId = 'senamakel' | 'drizzle' | 'pixel' | 'patch'

/** The ones who aren't in uniform, and what they think about. */
export const CAST_THOUGHTS: Record<CastId, string[]> = deepFreeze({
  senamakel: ['needs more stairs', 'who moved that wall', 'version 413', 'it was a sketch'],
  drizzle: ['cloudy. how nice', 'i smell tuesday', 'the tea knows'],
  pixel: ['my hoodie now', 'four of the same one', 'they hum in their sleep'],
  patch: ['ball?', 'you!!', 'smells like yellow', 'boof', 'i am helping'],
})

/** What senamakel says: before the door is open, and after. */
export const MAKER = deepFreeze({
  before: [
    "Hello. I'm senamakel. I drew this place. The bars were meant to be a trellis.",
    "Teeny went looking for the bug in here and decided it was me. I prefer 'known issue'.",
    'I left five mistakes in on purpose. Well. I left five mistakes in.',
    "I could unlock the front door. But then who'd have opened it?",
  ],
  after: [
    'You found all five. I should be cross. I put the kettle on instead.',
    "Go on, then. Take Teeny. I'll draw a bigger outside.",
  ],
})

export const maker = (found: number, pick: number) => at(safeFound(found) >= NEEDED ? MAKER.after : MAKER.before, pick)

const WEATHER = deepFreeze([
  'Light drizzle, then a door. I only do weather, dear, but that one was very clear.',
  'Warm and yellow all day, with somebody walking slightly behind you.',
  'Fog over the wardens. They will call it a policy.',
  'A bright spell, about as long as a football match.',
])

/** Drizzle's reading. Every other one is really a hint. */
export function weather(found: string[], pick: number): string {
  const seen = idsOf(found)
  const next = TEARS.find((t) => !seen.includes(t.id))
  const step = safeStep(pick)
  if (mod(step, 2) === 1) return at(WEATHER, Math.floor(step / 2))
  return next ? `I see a green light over ${next.on.toUpperCase()}. It wants to be touched. Bring a coat.` : 'I see north. North all the way up, and no ceiling on it.'
}

export const PIXEL = deepFreeze([
  "Oh, you're the new one! I'm Pixel. Teeny talks about the door all night. I mostly talk about curtains.",
  "This hoodie? It's Teeny's. There are four more, exactly the same. Go and look.",
  "If you two get out, I'm coming. I've packed. It's one lamp.",
  'Patch likes you. Patch likes everyone, but look, a special sort of likes.',
])
export const pixel = (pick: number) => at(PIXEL, pick)

export interface Fixture { on: PlatformId; x: number; z: number; reach: number; prompt: string; lines: string[] }

/** Things in the house with something to say. Teeny says it, or a note Teeny left does. */
export const FIXTURES: Fixture[] = deepFreeze([
  { on: 'home', x: -6.3, z: -6.6, reach: 1.5, prompt: 'try the bed', lines: ["that's my side. they're both my side.", 'i sleep nine minutes a night. the rest is staring.'] },
  { on: 'home', x: -8.3, z: -2.9, reach: 1.4, prompt: 'look through the hoodies', lines: ["black, black, black, and that one's for best. it's black.", 'i had a green one. we don’t talk about it.'] },
  { on: 'home', x: -7.6, z: 4.2, reach: 1.4, prompt: 'poke the duck', lines: ["that's the manager.", 'the duck has read my code. the duck said nothing. that’s how i knew.'] },
  { on: 'home', x: -7.9, z: 8, reach: 1.4, prompt: 'flush', lines: ['where does it go? genuinely. i’ve looked over the edge.', "it's a void with extra steps."] },
  { on: 'home', x: -5.8, z: 2.9, reach: 1.2, prompt: 'look in the mirror', lines: ["i check every morning. still round.", "you've got something on your face. it's a face."] },
  { on: 'home', x: 6.9, z: -7.6, reach: 1.6, prompt: 'read the screens', lines: ['work. i reply to strangers and pay my own rent. the left screen is just bars.', 'escape plan, version 412. step one is "door".'] },
  { on: 'home', x: -0.6, z: 6.3, reach: 1.2, prompt: 'check under the cushions', lines: ['three sparks and a biscuit. put the biscuit back.', "patch isn't allowed up here. patch has a favourite end."] },
])

export const fixtureLine = (f: Fixture, pick: number) => at(Array.isArray(f?.lines) ? f.lines.filter((s): s is string => typeof s === 'string') : [], pick)

export const NAMES = deepFreeze([
  'Pip', 'Dot', 'Bolt', 'Mox', 'Nib', 'Olly', 'Tock', 'Fizz', 'Bean', 'Lug', 'Wren', 'Zip', 'Moss', 'Quill', 'Hob', 'Peck',
  'Juno', 'Tam', 'Rook', 'Sprig', 'Gus', 'Ivy', 'Knot', 'Biscuit', 'Odd', 'Plum', 'Skip', 'Tuft', 'Una', 'Vim', 'Woz', 'Yam',
  'Clem', 'Dab', 'Echo', 'Fig', 'Gizmo', 'Hum', 'Inky', 'Jot',
])

export const LINES = deepFreeze({
  start: "psst. you. you're not walking in a circle. i'm on shift in a second, so be quick. or poke a question mark, they're all about me.",
  meet: "i'm teeny. everyone here thinks this is the whole world. it has bars on it. five things in here don't add up, and i think they're what holds the front door shut. i've got work to do, i've always got work to do. but say the word and i'll come along.",
  come: 'yes. finally. lead on, i’ll walk where you walk.',
  back: 'right. back to it. you know where i’ll be. i don’t, but the schedule does.',
  hunted: "the suits looked up. they never go past the loop, so if they get close, run for the edges.",
  caught: "they put us back in the middle and told us to have a nice cycle. we're keeping what we found.",
  open: "that's five. the front door just unlocked. north, past PLAN. wait for me, i'm coming. we're going out the front, like people.",
  gateShut: "it says no exit. that's how you know it's the exit.",
  rest: "i come here to look at the bars. if you squint they're just far away.",
})

/** What Teeny says when you talk again, in turn. */
export function advice(found: string[], pick: number): string {
  const seen = idsOf(found)
  const next = TEARS.find((t) => !seen.includes(t.id))
  if (!next) return LINES.open
  return at([
    `something's off at ${next.on.toUpperCase()}. look for the green light.`,
    'you came in from outside, right? what does weather feel like? be specific.',
    "if you want a break, there's a football at PLAY and a fire at REST. i'm not going anywhere. that's the problem.",
    'my house is past GROW, next door to the wardens. rent was cheap. come and meet the dog.',
  ], pick)
}
