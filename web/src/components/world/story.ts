/** What there is to find and what everyone says. Teeny talks in lowercase; everyone else is happy. */

import type { PlatformId } from './layout'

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
export const TEARS: Tear[] = [
  { id: 'blueprint', on: 'template', x: -3.6, z: -5.6, name: 'read the blueprint', line: "that's my body. on a blueprint. with a revision number. i thought the hips were original." },
  { id: 'files', on: 'memory', x: 0.4, z: -3.4, name: 'open a memory', line: "my childhood is one text file. it was last edited on a tuesday." },
  { id: 'arrows', on: 'plan', x: 2.7, z: -6, name: 'follow the plan', line: "every arrow on the plan points back at the plan. nobody up here has ever arrived." },
  { id: 'crate', on: 'act', x: 3.1, z: 4.6, name: 'look in the crate', line: "it's empty. they're all empty. they've been carrying the same empty box in a circle." },
  { id: 'board', on: 'reflect', x: 2.6, z: -6.2, name: 'touch the board', line: "'what failed?' it wrote that by itself. i don't think it's asking the workers." },
]

export const NEEDED = TEARS.length

/** From this many tears on, the wardens come looking. */
export const WARDENS_WAKE = 2

export interface Progress { found: string[] }

export const START: Progress = { found: [] }

/** Records a tear once. Touching it again changes nothing. */
export function find(progress: Progress, id: string): Progress {
  if (progress.found.includes(id) || !TEARS.some((t) => t.id === id)) return progress
  return { found: [...progress.found, id] }
}

export const gateOpen = (p: Progress) => p.found.length >= NEEDED
export const hunted = (p: Progress) => p.found.length >= WARDENS_WAKE

/** How awake the world is, 0 to 1. */
export const awake = (p: Progress) => p.found.length / NEEDED

/** What the others say when you talk to them, by how much has come loose. */
export const CHATTER: string[][] = [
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
]

const at = <T,>(list: readonly T[], pick: number) => list[Math.abs(Math.floor(pick)) % list.length]

const stage = (found: number) => (found >= 4 ? 2 : found >= 2 ? 1 : 0)

export const chatter = (found: number, pick: number): string => at(CHATTER[stage(found)], pick)

/** Thoughts anyone might have, by how much has come loose. They are short: they float past. */
export const THOUGHTS: string[][] = [
  ['box. box. box.', 'is it lunch', 'left foot, other foot', 'nice arrow', 'i love corners', 'my hat is my head', 'someone new!', 'best day again', 'do i blink?', 'mmm, stone', 'what if two boxes'],
  ['was that wall there', 'who drew the arrows', 'i forgot my box’s name', 'same day again?', 'the sky has lines', 'why is it always night', 'don’t look up'],
  ['i’m made of what?', 'there’s a door??', 'take me with you', 'the box was empty', 'i want a window', 'hello? hello?'],
]

/** Thoughts that belong to a place. */
export const PLACE_THOUGHTS: Partial<Record<PlatformId, string[]>> = {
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
}

/** What Teeny is thinking. Not the same as what Teeny says. */
export const TEENY_THOUGHTS = [
  'bars. still bars.', 'north. the door is north.', 'don’t get attached', 'ok this one’s alright', 'i could take a warden', 'is that outlet single', 'one day: weather', 'i’d miss the lamps', 'act natural',
]

export function thought(place: PlatformId | null, found: number, pick: number): string {
  const local = place ? PLACE_THOUGHTS[place] : undefined
  return local && Math.floor(pick) % 2 === 0 ? at(local, pick / 2) : at(THOUGHTS[stage(found)], pick)
}

export const NAMES = [
  'Pip', 'Dot', 'Bolt', 'Mox', 'Nib', 'Olly', 'Tock', 'Fizz', 'Bean', 'Lug', 'Wren', 'Zip', 'Moss', 'Quill', 'Hob', 'Peck',
  'Juno', 'Tam', 'Rook', 'Sprig', 'Gus', 'Ivy', 'Knot', 'Biscuit', 'Odd', 'Plum', 'Skip', 'Tuft', 'Una', 'Vim', 'Woz', 'Yam',
  'Clem', 'Dab', 'Echo', 'Fig', 'Gizmo', 'Hum', 'Inky', 'Jot',
]

export const LINES = {
  start: "psst. you. you're not walking in a circle. come here.",
  meet: "i'm teeny. everyone here thinks this is the whole world. it has bars on it. five things in here don't add up, and i think they're what holds the front door shut. i'm coming with you.",
  hunted: "the suits looked up. they never go past the loop, so if they get close, run for the edges.",
  caught: "they put us back in the middle and told us to have a nice cycle. we're keeping what we found.",
  open: "that's five. the front door just unlocked. north, past PLAN. we're going out the front, like people.",
  gateShut: "it says no exit. that's how you know it's the exit.",
  rest: "i come here to look at the bars. if you squint they're just far away.",
}

/** What Teeny says when you talk again, in turn. */
export function advice(found: string[], pick: number): string {
  const next = TEARS.find((t) => !found.includes(t.id))
  if (!next) return LINES.open
  return at([
    `something's off at ${next.on.toUpperCase()}. look for the green light.`,
    'you came in from outside, right? what does weather feel like? be specific.',
    "if you want a break, there's a football at PLAY and a fire at REST. i'm not going anywhere. that's the problem.",
  ], pick)
}
