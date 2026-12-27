/**
 * Where the page reads the journal and the inference ledger from.
 * `MIND_API_URL` is the base of an API that serves them at /mind and /ledger
 * (Teeny's previous runtime did; the current spine serves neither, so it is
 * normally unset and the counter and journal are left out). The older
 * `MIND_FEED_URL` pointed straight at /mind and is still honoured, with the
 * path taken off.
 */

const UNSAFE_CHARS = /[\s\x00-\x1f\x7f-\x9f\u200b-\u200f\u2028-\u202f\u2060-\u206f\ufeff\\]/
const SCHEME_PREFIX = /^[a-zA-Z][a-zA-Z0-9+.-]*:/
const USERINFO_IN_AUTHORITY = /^https?:\/\/[^/?#]*@/i

function hasUnsafePathSegments(pathname: string): boolean {
  if (!pathname) return false
  const parts = pathname.split('/')
  for (let i = 1; i < parts.length; i++) {
    const seg = parts[i]
    if (!seg || seg === '.' || seg === '..') return true
    try {
      const decoded = decodeURIComponent(seg)
      if (decoded === '.' || decoded === '..' || /[\x00-\x1f\x7f-\x9f\u200b-\u200f\u2028-\u202f\u2060-\u206f\ufeff/\\]/.test(decoded)) return true
    } catch {
      return true
    }
  }
  return false
}

export function apiUrl(path: string): string | undefined {
  if (typeof path !== 'string' || UNSAFE_CHARS.test(path)) return undefined
  if (path.startsWith('//') || SCHEME_PREFIX.test(path)) return undefined
  const api = process.env.MIND_API_URL?.trim()
  const feed = process.env.MIND_FEED_URL?.trim()
  const rawBase = api || feed
  if (!rawBase || UNSAFE_CHARS.test(rawBase) || USERINFO_IN_AUTHORITY.test(rawBase)) return undefined
  const rawAfterAuthority = rawBase.replace(/^https?:\/\/[^/?#]*/i, '')
  if (rawAfterAuthority && !rawAfterAuthority.startsWith('?') && !rawAfterAuthority.startsWith('#')) {
    if (hasUnsafePathSegments(rawAfterAuthority.replace(/\/+$/, ''))) return undefined
  }
  let parsed: URL
  try {
    parsed = new URL(rawBase)
  } catch {
    return undefined
  }
  if ((parsed.protocol !== 'http:' && parsed.protocol !== 'https:') || !parsed.hostname || parsed.hostname.includes('%')) {
    return undefined
  }
  if (parsed.username || parsed.password || parsed.search || parsed.hash) return undefined
  let basePath = parsed.pathname.replace(/\/+$/, '')
  if (hasUnsafePathSegments(basePath)) return undefined
  if (!api) basePath = basePath.replace(/\/mind$/, '')

  const splitIdx = path.search(/[?#]/)
  const rawPathPart = splitIdx === -1 ? path : path.slice(0, splitIdx)
  const queryAndHash = splitIdx === -1 ? '' : path.slice(splitIdx)
  const normalizedPathPart = !rawPathPart ? '' : rawPathPart.startsWith('/') ? rawPathPart : `/${rawPathPart}`
  if (hasUnsafePathSegments(normalizedPathPart)) return undefined

  return `${parsed.origin}${basePath}${normalizedPathPart}${queryAndHash}`
}

/**
 * One fetch against the bot: a short timeout and no throwing, because
 * anything short of a good answer reads as unavailable, which the page
 * says plainly, so a bot that is down never takes the page with it.
 */
export async function readApi<T>(
  path: string,
  options: { revalidate?: number; check?: (body: unknown) => boolean } = {},
): Promise<T | undefined> {
  const url = apiUrl(path)
  if (!url) return undefined
  const rev = options.revalidate
  const cacheOpt =
    rev !== undefined && Number.isFinite(rev) && rev <= 0
      ? { cache: 'no-store' as const }
      : { next: { revalidate: rev !== undefined && Number.isFinite(rev) ? rev : 60 } }
  try {
    const response = await fetch(url, {
      ...cacheOpt,
      signal: AbortSignal.timeout(5_000),
    })
    if (!response.ok) return undefined
    const body = (await response.json()) as unknown
    if (options.check && !options.check(body)) return undefined
    return body as T
  } catch {
    return undefined
  }
}
