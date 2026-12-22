/** What there is to find and what everyone says. Teeny talks in lowercase; the workers are happy. */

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

/** What the workers say, by how much has come loose. */
export const CHATTER: string[][] = [
  [
    'Good cycle! It is always a good cycle.',
    'I carry the box. The box is carried. What a day!',
    'The ceiling? What a funny word. Ceiling!',
    'We put it down over there, and then we pick it up. Efficient!',
    'You are out of uniform, friend. I will not tell.',
    'I had a dream once. It was this.',
  ],
  [
    'Did the floor just say something?',
    'I have been here before. I mean, today.',
    'I tried to remember my name and got a colour.',
    'The wardens are smiling less. Is that allowed?',
    'I counted the bars. Then somebody uncounted them.',
  ],
  [
    'I put the box down. Nothing happened. NOTHING HAPPENED.',
    'Where does the arrow go, Teeny?',
    'If you get out, leave the door open.',
    'My hands are made of letters. They are lovely letters.',
  ],
]

export function chatter(found: number, pick: number): string {
  const set = CHATTER[found >= 4 ? 2 : found >= 2 ? 1 : 0]
  return set[Math.abs(Math.floor(pick)) % set.length]
}

export const LINES = {
  start: "they told me this is the world. it has a loop, a snack schedule and bars on the sky.",
  hunted: "the suits looked up. walk faster, tiny.",
  caught: "they put me back in the middle and told me to have a nice cycle. i'm keeping what i found.",
  open: "that's five. the front door just unlocked. north, past PLAN. i'm leaving through the front.",
  gateShut: "it says no exit. that's how you know it's the exit.",
}
