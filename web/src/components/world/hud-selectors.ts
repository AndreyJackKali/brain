import { TODO, type TodoId } from './activities'
import { TOPICS, type TopicId } from './about'
import { FIRST_HUD, type Hud, type Phase } from './game'
import { NEEDED, TEARS, WARDENS_WAKE } from './story'

export interface PhaseDescriptor {
  id: Phase
  interactiveWorld: boolean
  hudVisible: boolean
  allowsCameraOrbitWhenUnblocked: boolean
}

export interface HudCompletionSummary {
  phase: Phase
  tearsFound: number
  tearsNeeded: number
  awakeningRatio: number
  wardensAlerted: boolean
  gateUnlocked: boolean
  todosDone: number
  todosTotal: number
  topicsSeen: number
  topicsTotal: number
  overallCompletionRatio: number
}

const PHASE_LIST: readonly PhaseDescriptor[] = [
  { id: 'title', interactiveWorld: false, hudVisible: false, allowsCameraOrbitWhenUnblocked: false },
  { id: 'dress', interactiveWorld: false, hudVisible: false, allowsCameraOrbitWhenUnblocked: false },
  { id: 'play', interactiveWorld: true, hudVisible: true, allowsCameraOrbitWhenUnblocked: true },
  { id: 'leaving', interactiveWorld: false, hudVisible: true, allowsCameraOrbitWhenUnblocked: false },
  { id: 'out', interactiveWorld: false, hudVisible: false, allowsCameraOrbitWhenUnblocked: false },
]

export const PHASE_BY_ID: Readonly<Record<Phase, PhaseDescriptor>> = (() => {
  const map = Object.create(null) as Record<Phase, PhaseDescriptor>
  for (const item of PHASE_LIST) {
    map[item.id] = Object.freeze({ ...item })
  }
  return Object.freeze(map)
})()

const VALID_TODOS = new Set<TodoId>(TODO.map((t) => t.id))
const VALID_TOPICS = new Set<TopicId>(TOPICS.map((t) => t.id))

export function lookupPhaseDescriptor(phase: string): PhaseDescriptor | null {
  if (typeof phase !== 'string' || !Object.hasOwn(PHASE_BY_ID, phase)) return null
  return PHASE_BY_ID[phase as Phase]
}

export function summarizeHudCompletion(hud: Hud = FIRST_HUD): HudCompletionSummary {
  const phase: Phase = Object.hasOwn(PHASE_BY_ID, hud.phase) ? hud.phase : FIRST_HUD.phase
  const rawFound = Number.isFinite(hud.found) ? Math.floor(hud.found) : 0
  const tearsFound = Math.max(0, Math.min(NEEDED, rawFound))
  const todoSet = new Set<TodoId>(
    Array.isArray(hud.done) ? hud.done.filter((id): id is TodoId => VALID_TODOS.has(id)) : [],
  )
  const topicSet = new Set<TopicId>(
    Array.isArray(hud.seen) ? hud.seen.filter((id): id is TopicId => VALID_TOPICS.has(id)) : [],
  )
  const totalMilestones = TEARS.length + TODO.length + TOPICS.length
  const completedMilestones = tearsFound + todoSet.size + topicSet.size
  return Object.freeze({
    phase,
    tearsFound,
    tearsNeeded: NEEDED,
    awakeningRatio: NEEDED > 0 ? tearsFound / NEEDED : 1,
    wardensAlerted: tearsFound >= WARDENS_WAKE,
    gateUnlocked: tearsFound >= NEEDED,
    todosDone: todoSet.size,
    todosTotal: TODO.length,
    topicsSeen: topicSet.size,
    topicsTotal: TOPICS.length,
    overallCompletionRatio: totalMilestones > 0 ? completedMilestones / totalMilestones : 1,
  })
}
