import type { ComponentProps, JSX } from "react"
import type { PresenceKind } from "@/lib/presence"
import {
  CodeIcon,
  FomoIcon,
  GitHubIcon,
  MoltbookIcon,
  PresenceIcon,
  PumpIcon,
  SolanaIcon,
  TelegramIcon,
  XIcon,
} from "./brand"

type BrandIconComponent = (props: ComponentProps<"svg">) => JSX.Element

const PRESENCE_ICON_KINDS = Object.freeze([
  "x",
  "telegram",
  "fomo",
  "github",
  "moltbook",
  "solana",
  "pumpfun",
] as const satisfies readonly PresenceKind[])

const ICON_BY_KIND: Record<PresenceKind, BrandIconComponent> = Object.assign(
  Object.create(null) as Record<PresenceKind, BrandIconComponent>,
  {
    x: XIcon,
    telegram: TelegramIcon,
    fomo: FomoIcon,
    github: GitHubIcon,
    moltbook: MoltbookIcon,
    solana: SolanaIcon,
    pumpfun: PumpIcon,
  }
)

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

function normalizePresenceIconKind(raw: unknown): PresenceKind | null {
  if (typeof raw !== "string" || hasUnsafeControlOrFormatChar(raw)) return null
  const normalized = raw.trim().toLowerCase()
  if (!normalized || !Object.hasOwn(ICON_BY_KIND, normalized)) return null
  return normalized as PresenceKind
}

function resolvePresenceIcon(kind: unknown): BrandIconComponent | null {
  const normalized = normalizePresenceIconKind(kind)
  return normalized ? ICON_BY_KIND[normalized] : null
}

export {
  XIcon,
  TelegramIcon,
  GitHubIcon,
  FomoIcon,
  SolanaIcon,
  MoltbookIcon,
  PumpIcon,
  CodeIcon,
  PresenceIcon,
  PRESENCE_ICON_KINDS,
  normalizePresenceIconKind,
  resolvePresenceIcon,
}
export type { BrandIconComponent }
