import {
  assemble,
  parseReceipts,
  receiptCount,
  receiptLabel,
  type Receipt,
  type Receipts,
} from "./receipts"

const KNOWN_RECEIPT_KINDS = Object.freeze([
  "x.post",
  "x.reply",
  "x.quote",
  "x.thread",
  "x.like",
  "moltbook.post",
  "moltbook.comment",
  "moltbook.upvote",
  "moltbook.follow",
  "moltbook.subscribe",
  "github.push",
  "github.open-pr",
  "github.comment",
  "github.create-repo",
  "github.fork",
  "build.shipped",
  "wallet.paid",
  "wallet.bought",
  "giveaway.published",
  "bounty.opened",
  "bounty.picked",
  "mail.sent",
  "telegram.sent",
] as const)

type KnownReceiptKind = (typeof KNOWN_RECEIPT_KINDS)[number]

const RECEIPT_FAMILIES = Object.freeze([
  "x",
  "moltbook",
  "github",
  "build",
  "wallet",
  "giveaway",
  "bounty",
  "mail",
  "telegram",
] as const)

type ReceiptFamily = (typeof RECEIPT_FAMILIES)[number]

const KIND_REGEX = /^[a-z]+(?:\.[a-z0-9-]+)+$/

const FAMILY_LOOKUP: Record<string, ReceiptFamily> = Object.assign(
  Object.create(null) as Record<string, ReceiptFamily>,
  Object.fromEntries(RECEIPT_FAMILIES.map((family) => [family, family]))
)

const FORBIDDEN_KEYS = new Set(["__proto__", "constructor", "prototype", "toString", "valueOf"])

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

function normalizeReceiptKind(raw: unknown): string | null {
  if (typeof raw !== "string" || hasUnsafeControlOrFormatChar(raw)) return null
  const key = raw.trim().toLowerCase()
  if (!key || key.length > 40 || FORBIDDEN_KEYS.has(key) || !KIND_REGEX.test(key)) return null
  return key
}

function normalizeReceiptFamily(raw: unknown): ReceiptFamily | null {
  if (typeof raw !== "string" || hasUnsafeControlOrFormatChar(raw)) return null
  const key = raw.trim().toLowerCase()
  if (!key || !Object.hasOwn(FAMILY_LOOKUP, key)) return null
  return FAMILY_LOOKUP[key]
}

function sanitizeWholeCount(raw: unknown): number | null {
  if (typeof raw !== "number" || !Number.isSafeInteger(raw) || raw < 0) return null
  return raw === 0 ? 0 : raw
}

function indexReceiptTally(receipts: Receipts | null | undefined): Readonly<Record<string, number>> | undefined {
  if (!receipts || receipts.source !== "live" || !Array.isArray(receipts.tally)) {
    return undefined
  }
  const table = Object.create(null) as Record<string, number>
  for (const row of receipts.tally) {
    if (!row || typeof row !== "object") continue
    const kind = normalizeReceiptKind(row.kind)
    const count = sanitizeWholeCount(row.count)
    if (!kind || count === null) continue
    table[kind] = (Object.hasOwn(table, kind) ? table[kind] : 0) + count
  }
  return Object.freeze(table)
}

function indexLatestReceiptsBySeq(
  receipts: Receipts | null | undefined
): Readonly<Record<string, Readonly<Receipt>>> {
  const table = Object.create(null) as Record<string, Readonly<Receipt>>
  if (!receipts || receipts.source !== "live" || !Array.isArray(receipts.latest)) {
    return Object.freeze(table)
  }
  const head = sanitizeWholeCount(receipts.head) ?? 0
  for (const item of receipts.latest) {
    if (!item || typeof item !== "object") continue
    const kind = normalizeReceiptKind(item.kind)
    if (
      !kind ||
      typeof item.seq !== "number" ||
      !Number.isSafeInteger(item.seq) ||
      item.seq <= 0 ||
      item.seq > head ||
      typeof item.at !== "string" ||
      hasUnsafeControlOrFormatChar(item.at)
    ) {
      continue
    }
    const key = String(item.seq)
    if (!Object.hasOwn(table, key)) {
      table[key] = Object.freeze({
        seq: item.seq,
        at: item.at,
        kind,
        ...(typeof item.url === "string" ? { url: item.url } : {}),
      })
    }
  }
  return Object.freeze(table)
}

function selectReceiptKindCount(receipts: Receipts | null | undefined, rawKind: unknown): number | undefined {
  const kind = normalizeReceiptKind(rawKind)
  if (!kind) return undefined
  const indexed = indexReceiptTally(receipts)
  if (!indexed) return undefined
  return Object.hasOwn(indexed, kind) ? indexed[kind] : 0
}

function selectReceiptFamilyCount(receipts: Receipts | null | undefined, rawFamily: unknown): number | undefined {
  const family = normalizeReceiptFamily(rawFamily)
  if (!family) return undefined
  const indexed = indexReceiptTally(receipts)
  if (!indexed) return undefined
  const prefix = `${family}.`
  let sum = 0
  for (const kind of Object.keys(indexed)) {
    if (kind.startsWith(prefix)) {
      sum += indexed[kind]
    }
  }
  return sum === 0 ? 0 : sum
}

function selectReceiptKindShare(receipts: Receipts | null | undefined, rawKind: unknown): number | undefined {
  const kind = normalizeReceiptKind(rawKind)
  if (!kind) return undefined
  const indexed = indexReceiptTally(receipts)
  if (!indexed) return undefined
  let total = 0
  for (const k of Object.keys(indexed)) {
    total += indexed[k]
  }
  if (total <= 0) return 0
  const count = Object.hasOwn(indexed, kind) ? indexed[kind] : 0
  const ratio = count / total
  return ratio === 0 ? 0 : ratio
}

export {
  KNOWN_RECEIPT_KINDS,
  RECEIPT_FAMILIES,
  assemble,
  indexLatestReceiptsBySeq,
  indexReceiptTally,
  normalizeReceiptFamily,
  normalizeReceiptKind,
  parseReceipts,
  receiptCount,
  receiptLabel,
  selectReceiptFamilyCount,
  selectReceiptKindCount,
  selectReceiptKindShare,
  type KnownReceiptKind,
  type ReceiptFamily,
}
