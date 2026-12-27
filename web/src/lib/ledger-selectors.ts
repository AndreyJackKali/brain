import {
  LANES,
  LANE_META,
  grandTotal,
  isValidTotals,
  zeroTokens,
  type Inference,
  type Lane,
  type LaneTotals,
  type Tokens,
  type Totals,
} from "./ledger"

const LEDGER_LANES = Object.freeze(["mascot", "brain"] as const satisfies readonly Lane[])

const LANE_LOOKUP: Record<string, Lane> = Object.assign(
  Object.create(null) as Record<string, Lane>,
  Object.fromEntries(LEDGER_LANES.map((lane) => [lane, lane]))
)

const FORBIDDEN_SOURCE_KEYS = new Set(["__proto__", "constructor", "prototype"])

interface TokenEfficiency {
  readonly cachedShare: number
  readonly reasoningShare: number
}

function hasUnsafeControlOrFormatChar(value: string): boolean {
  for (let i = 0; i < value.length; i += 1) {
    const code = value.charCodeAt(i)
    if (
      code <= 0x1f ||
      (code >= 0x7f && code <= 0x9f) ||
      (code >= 0x200b && code <= 0x200f) ||
      (code >= 0x202a && code <= 0x202e) ||
      (code >= 0x2060 && code <= 0x2069) ||
      code === 0xfeff ||
      (code >= 0xd800 && code <= 0xdfff)
    ) {
      return true
    }
  }
  return false
}

function normalizeLedgerLane(raw: unknown): Lane | null {
  if (typeof raw !== "string" || hasUnsafeControlOrFormatChar(raw)) return null
  const key = raw.trim().toLowerCase()
  if (!key || !Object.hasOwn(LANE_LOOKUP, key)) return null
  return LANE_LOOKUP[key]
}

function isWholeNonNegative(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0
}

function computeTokenEfficiency(tokens: Tokens | null | undefined): TokenEfficiency | null {
  if (!tokens || typeof tokens !== "object") return null
  const { input, output, reasoning, cached, total } = tokens
  if (
    !isWholeNonNegative(input) ||
    !isWholeNonNegative(output) ||
    !isWholeNonNegative(reasoning) ||
    !isWholeNonNegative(cached) ||
    !isWholeNonNegative(total) ||
    cached > input ||
    reasoning > output
  ) {
    return null
  }
  const cachedShare = input === 0 ? 0 : Math.min(1, Math.max(0, cached / input))
  const reasoningShare = output === 0 ? 0 : Math.min(1, Math.max(0, reasoning / output))
  return Object.freeze({
    cachedShare: cachedShare === 0 ? 0 : cachedShare,
    reasoningShare: reasoningShare === 0 ? 0 : reasoningShare,
  })
}

function selectLaneTotals(totals: Totals | null | undefined, rawLane: unknown): LaneTotals | null {
  const lane = normalizeLedgerLane(rawLane)
  if (!lane || !isValidTotals(totals)) return null
  return totals.lanes[lane]
}

function selectSourceLaneTotals(totals: Totals | null | undefined, rawSource: unknown): LaneTotals | null {
  if (typeof rawSource !== "string" || hasUnsafeControlOrFormatChar(rawSource)) return null
  const key = rawSource.trim()
  if (!key || FORBIDDEN_SOURCE_KEYS.has(key) || !isValidTotals(totals)) return null
  return Object.hasOwn(totals.sources, key) ? totals.sources[key] : null
}

function filterEntriesByLane(
  entries: readonly Inference[] | null | undefined,
  rawLane: unknown
): readonly Inference[] {
  const lane = normalizeLedgerLane(rawLane)
  if (!lane || !Array.isArray(entries)) return Object.freeze([])
  return Object.freeze(entries.filter((entry) => Boolean(entry && typeof entry === "object" && entry.lane === lane)))
}

export {
  LANES,
  LANE_META,
  LEDGER_LANES,
  computeTokenEfficiency,
  filterEntriesByLane,
  grandTotal,
  normalizeLedgerLane,
  selectLaneTotals,
  selectSourceLaneTotals,
  zeroTokens,
}
export type { Inference, Lane, LaneTotals, TokenEfficiency, Tokens, Totals }
