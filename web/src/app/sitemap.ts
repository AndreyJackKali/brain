import type { MetadataRoute } from "next"

// Rendered once at build time: the site is a static export.
export const dynamic = "force-static"

const DEFAULT_SITE_URL = "https://tinyterminal.wiki"
const MAX_DECODE_DEPTH = 8
const UNSAFE_RAW_CHAR = /[\s\x00-\x1f\x7f-\x9f\u00ad\u061c\u180e\u200b-\u200f\u2028-\u202f\u2060-\u206f\ufeff\ufffd\\]/
const UNSAFE_DECODED_CHAR = /[\x00-\x1f\x7f-\x9f\u00ad\u061c\u180e\u200b-\u200f\u2028-\u202f\u2060-\u206f\ufeff\ufffd/\\]/
const USERINFO_IN_AUTHORITY = /^https?:\/\/[^/?#]*@/i

function hasLoneSurrogate(text: string): boolean {
  for (let i = 0; i < text.length; i += 1) {
    const code = text.charCodeAt(i)
    if (code >= 0xd800 && code <= 0xdbff) {
      const next = i + 1 < text.length ? text.charCodeAt(i + 1) : 0
      if (next < 0xdc00 || next > 0xdfff) return true
      i += 1
    } else if (code >= 0xdc00 && code <= 0xdfff) {
      return true
    }
  }
  return false
}

function hasUnsafeSegment(seg: string): boolean {
  if (!seg) return false
  if (seg === "." || seg === "..") return true
  let current = seg
  for (let depth = 0; depth < MAX_DECODE_DEPTH && current.includes("%"); depth += 1) {
    try {
      const decoded = decodeURIComponent(current)
      if (decoded === "." || decoded === ".." || hasLoneSurrogate(decoded) || UNSAFE_DECODED_CHAR.test(decoded)) {
        return true
      }
      if (decoded === current) return false
      current = decoded
    } catch {
      return true
    }
  }
  if (current.includes("%")) {
    try {
      if (decodeURIComponent(current) !== current) return true
    } catch {
      return true
    }
  }
  return false
}

function hasUnsafePath(pathname: string): boolean {
  return pathname.split("/").some((seg) => hasUnsafeSegment(seg))
}

export function resolveSiteUrl(raw: string | undefined): string {
  const candidate = (raw ?? "").trim()
  if (
    candidate
    && !hasLoneSurrogate(candidate)
    && !UNSAFE_RAW_CHAR.test(candidate)
    && !USERINFO_IN_AUTHORITY.test(candidate)
  ) {
    const rawAfterAuthority = candidate.replace(/^https?:\/\/[^/?#]*/i, "")
    if (rawAfterAuthority.startsWith("?") || rawAfterAuthority.startsWith("#")) return DEFAULT_SITE_URL
    if (rawAfterAuthority && hasUnsafePath(rawAfterAuthority)) return DEFAULT_SITE_URL
    try {
      const parsed = new URL(candidate)
      if (
        (parsed.protocol === "http:" || parsed.protocol === "https:")
        && parsed.hostname
        && !parsed.hostname.includes("%")
        && !parsed.username
        && !parsed.password
        && !parsed.search
        && !parsed.hash
        && !hasUnsafePath(parsed.pathname)
      ) {
        const cleanPath = parsed.pathname.replace(/\/{2,}/g, "/").replace(/\/+$/, "")
        return `${parsed.origin}${cleanPath}`
      }
    } catch {
      // Fall back to default site URL below.
    }
  }
  return DEFAULT_SITE_URL
}

/** The world I live in, with everything about me in it, and my campaign in Glasgow. */
export default function sitemap(): MetadataRoute.Sitemap {
  const siteUrl = resolveSiteUrl(process.env.NEXT_PUBLIC_SITE_URL)
  return [
    { url: siteUrl, changeFrequency: "daily", priority: 1 },
    { url: `${siteUrl}/glasgow/`, changeFrequency: "weekly", priority: 0.8 },
  ]
}
