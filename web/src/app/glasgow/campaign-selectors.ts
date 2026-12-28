import { DATES, ELECTION_URL, NEEDS, PROMISES, RULES_2024_URL, type ElectionDate } from './campaign'

export type CampaignPhase =
  | 'pre-nominations'
  | 'nominations-open'
  | 'awaiting-ballot'
  | 'voting-open'
  | 'election-closed'

export interface NominationThreshold {
  readonly proposersRequired: number
  readonly sponsorsRequired: number
  readonly totalStudentSignatures: number
  readonly maxCandidatesPerStudent: number
}

const STRICT_ISO_RE = /^(\d{4})-(\d{2})-(\d{2})T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})$/

function parseStrictUtcMs(raw: unknown): number | null {
  if (typeof raw !== 'string' || raw !== raw.trim()) return null
  const match = STRICT_ISO_RE.exec(raw)
  if (!match) return null
  const datePart = `${match[1]}-${match[2]}-${match[3]}`
  const cal = new Date(`${datePart}T00:00:00Z`)
  if (Number.isNaN(cal.getTime()) || cal.toISOString().slice(0, 10) !== datePart) return null
  const ms = Date.parse(raw)
  return Number.isFinite(ms) ? ms : null
}

const MILESTONE_MS: readonly number[] = Object.freeze(
  DATES.map((d) => {
    const ms = parseStrictUtcMs(d.at)
    if (ms === null) {
      throw new Error(`Invalid Glasgow campaign milestone timestamp: ${d.at}`)
    }
    return ms
  })
)

export function selectCampaignPhase(nowIso: unknown): CampaignPhase | undefined {
  const nowMs = parseStrictUtcMs(nowIso)
  if (nowMs === null) return undefined
  if (nowMs < MILESTONE_MS[0]) return 'pre-nominations'
  if (nowMs < MILESTONE_MS[1]) return 'nominations-open'
  if (nowMs < MILESTONE_MS[2]) return 'awaiting-ballot'
  if (nowMs < MILESTONE_MS[3]) return 'voting-open'
  return 'election-closed'
}

export function selectNextElectionMilestone(nowIso: unknown): Readonly<ElectionDate> | null | undefined {
  const nowMs = parseStrictUtcMs(nowIso)
  if (nowMs === null) return undefined
  for (let i = 0; i < DATES.length; i += 1) {
    if (MILESTONE_MS[i] > nowMs) {
      return Object.freeze({ ...DATES[i] })
    }
  }
  return null
}

export function summarizeNominationRequirements(): NominationThreshold {
  const nums = NEEDS.map((n) => Number.parseInt(n.figure, 10))
  const proposers = nums[0] ?? 0
  const sponsors = nums[1] ?? 0
  const maxPerStudent = nums[2] ?? 1
  return Object.freeze({
    proposersRequired: proposers,
    sponsorsRequired: sponsors,
    totalStudentSignatures: proposers + sponsors,
    maxCandidatesPerStudent: maxPerStudent,
  })
}

export function listCampaignPromises(): readonly Readonly<{ title: string; text: string }>[] {
  return Object.freeze(PROMISES.map((p) => Object.freeze({ title: p.title, text: p.text })))
}

export { ELECTION_URL, RULES_2024_URL }
