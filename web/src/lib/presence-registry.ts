import {
  BRAIN_URL,
  PRESENCE,
  TINY_LINKS,
  TINY_MINT,
  WALLET,
  X_FOLLOW_URL,
  X_MENTION_URL,
  type Presence,
  type PresenceKind,
} from "./presence"

const PRESENCE_KINDS = Object.freeze([
  "x",
  "telegram",
  "fomo",
  "github",
  "moltbook",
  "solana",
  "pumpfun",
] as const satisfies readonly PresenceKind[])

type TinyMarketLabel = (typeof TINY_LINKS)[number]["label"]

const TINY_MARKET_LABELS = Object.freeze(
  TINY_LINKS.map((item) => item.label) as readonly TinyMarketLabel[]
)

const KIND_LOOKUP: Record<string, PresenceKind> = Object.assign(
  Object.create(null) as Record<string, PresenceKind>,
  Object.fromEntries(PRESENCE_KINDS.map((kind) => [kind, kind]))
)

const PRESENCE_BY_KIND: Readonly<Record<PresenceKind, Readonly<Presence>>> = Object.freeze(
  Object.assign(
    Object.create(null) as Record<PresenceKind, Readonly<Presence>>,
    Object.fromEntries(PRESENCE.map((entry) => [entry.kind, Object.freeze({ ...entry })]))
  )
)

const TINY_LINK_BY_LABEL: Readonly<Record<TinyMarketLabel, Readonly<{ label: TinyMarketLabel; href: string }>>> =
  Object.freeze(
    Object.assign(
      Object.create(null) as Record<TinyMarketLabel, Readonly<{ label: TinyMarketLabel; href: string }>>,
      Object.fromEntries(TINY_LINKS.map((link) => [link.label, Object.freeze({ ...link })]))
    )
  )

const VERIFIED_DESTINATIONS: ReadonlySet<string> = new Set([
  BRAIN_URL,
  X_FOLLOW_URL,
  X_MENTION_URL,
  ...PRESENCE.map((entry) => entry.href),
  ...TINY_LINKS.map((link) => link.href),
])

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

function normalizePresenceKind(raw: unknown): PresenceKind | null {
  if (typeof raw !== "string" || hasUnsafeControlOrFormatChar(raw)) return null
  const key = raw.trim().toLowerCase()
  if (!key || !Object.hasOwn(KIND_LOOKUP, key)) return null
  return KIND_LOOKUP[key]
}

function getPresenceEntry(raw: unknown): Readonly<Presence> | null {
  const kind = normalizePresenceKind(raw)
  return kind ? PRESENCE_BY_KIND[kind] : null
}

function getTinyMarketLink(raw: unknown): Readonly<{ label: TinyMarketLabel; href: string }> | null {
  if (typeof raw !== "string" || hasUnsafeControlOrFormatChar(raw)) return null
  const key = raw.trim().toLowerCase() as TinyMarketLabel
  if (!key || !Object.hasOwn(TINY_LINK_BY_LABEL, key)) return null
  return TINY_LINK_BY_LABEL[key]
}

function isVerifiedTeenyDestination(rawHref: unknown): boolean {
  if (typeof rawHref !== "string" || hasUnsafeControlOrFormatChar(rawHref)) return false
  const trimmed = rawHref.trim()
  if (!trimmed || !VERIFIED_DESTINATIONS.has(trimmed)) return false
  try {
    const parsed = new URL(trimmed)
    return parsed.protocol === "https:" && !parsed.username && !parsed.password && !parsed.port
  } catch {
    return false
  }
}

export {
  BRAIN_URL,
  PRESENCE_BY_KIND,
  PRESENCE_KINDS,
  TINY_LINK_BY_LABEL,
  TINY_MARKET_LABELS,
  TINY_MINT,
  WALLET,
  getPresenceEntry,
  getTinyMarketLink,
  isVerifiedTeenyDestination,
  normalizePresenceKind,
}
export type { Presence, PresenceKind, TinyMarketLabel }
