/**
 * Reads from public GitHub repositories, server-side and cached (ISR). Every
 * read fails soft: the caller gets a status it can tell apart from content,
 * so "not there" and "GitHub did not answer" never look the same.
 */

export const BRANCH = 'main'

const MAX_DECODE_DEPTH = 8
const MAX_REVALIDATE_SECONDS = 31_536_000
const OWNER_RE = /^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$/
const REPO_NAME_RE = /^[A-Za-z0-9._-]{1,100}$/
const UNSAFE_PATH_CHAR =
  /[\x00-\x1f\x7f-\x9f\\\u00ad\u061c\u115f\u1160\u17b4\u17b5\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\u2800\u3164\ufeff\uffa0]/
const TOKEN_RE = /^[\x21-\x7e]+$/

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

function isValidRepo(repo: string): boolean {
  if (typeof repo !== 'string') return false
  const parts = repo.split('/')
  if (parts.length !== 2) return false
  const [owner, name] = parts
  if (!OWNER_RE.test(owner) || !REPO_NAME_RE.test(name)) return false
  if (name === '.' || name === '..' || /\.git$/i.test(name)) return false
  return true
}

function hasUnsafeDecodedSegment(seg: string): boolean {
  let current = seg
  for (let depth = 0; depth < MAX_DECODE_DEPTH && current.includes('%'); depth += 1) {
    try {
      const decoded = decodeURIComponent(current)
      if (
        decoded === '.'
        || decoded === '..'
        || decoded.includes('/')
        || hasLoneSurrogate(decoded)
        || UNSAFE_PATH_CHAR.test(decoded)
      ) {
        return true
      }
      if (decoded === current) return false
      current = decoded
    } catch {
      // Literal '%' in a filename segment is safe because encodeURIComponent re-encodes it.
      return false
    }
  }
  if (current.includes('%')) {
    try {
      if (decodeURIComponent(current) !== current) return true
    } catch {
      return false
    }
  }
  return false
}

function normalizeSegments(path: string, allowEmpty: boolean): string[] | null {
  if (typeof path !== 'string' || hasLoneSurrogate(path) || UNSAFE_PATH_CHAR.test(path)) return null
  const trimmed = path.replace(/^\/+|\/+$/g, '')
  if (!trimmed) return allowEmpty ? [] : null
  const segments = trimmed.split('/')
  for (const seg of segments) {
    if (!seg || seg === '.' || seg === '..' || hasUnsafeDecodedSegment(seg)) return null
  }
  return segments
}

function isSafeTreeEntryPath(entryPath: string): boolean {
  if (!entryPath || entryPath.startsWith('/') || entryPath.endsWith('/')) return false
  return normalizeSegments(entryPath, false) !== null
}

function cacheOptions(revalidate: number): { cache: 'no-store' } | { next: { revalidate: number } } {
  if (typeof revalidate !== 'number' || !Number.isFinite(revalidate)) return { cache: 'no-store' }
  const seconds = Math.floor(revalidate)
  if (seconds <= 0) return { cache: 'no-store' }
  return { next: { revalidate: Math.min(seconds, MAX_REVALIDATE_SECONDS) } }
}

export function githubHeaders(): Record<string, string> {
  const headers: Record<string, string> = { accept: 'application/vnd.github+json' }
  const rawToken = process.env.GITHUB_TOKEN
  const token = typeof rawToken === 'string' ? rawToken.trim() : ''
  if (token && TOKEN_RE.test(token)) headers.authorization = `Bearer ${token}`
  return headers
}

/** A file's text, `missing` on a 404, `unavailable` on anything else (an error, a timeout, a 5xx, a rate limit). */
export type RawRead = { status: 'ok'; text: string } | { status: 'missing' } | { status: 'unavailable' }

export async function readRaw(repo: string, path: string, revalidate: number): Promise<RawRead> {
  if (!isValidRepo(repo)) return { status: 'unavailable' }
  const segments = normalizeSegments(path, false)
  if (!segments) return { status: 'unavailable' }
  try {
    const encodedPath = segments.map(encodeURIComponent).join('/')
    const response = await fetch(`https://raw.githubusercontent.com/${repo}/${BRANCH}/${encodedPath}`, {
      ...cacheOptions(revalidate),
      signal: AbortSignal.timeout(6_000),
    })
    if (response.status === 404) return { status: 'missing' }
    return response.ok ? { status: 'ok', text: await response.text() } : { status: 'unavailable' }
  } catch {
    return { status: 'unavailable' }
  }
}

/** One file from a public repository, or undefined on anything but a 200. */
export async function raw(repo: string, path: string, revalidate: number): Promise<string | undefined> {
  const read = await readRaw(repo, path, revalidate)
  return read.status === 'ok' ? read.text : undefined
}

/**
 * The paths under `dir` on the branch (relative to it), through the git trees
 * API: `missing` when the directory does not exist, `unavailable` when GitHub
 * did not answer.
 */
export async function listTree(
  repo: string,
  dir: string,
  revalidate: number,
): Promise<{ status: 'ok'; paths: string[] } | { status: 'missing' } | { status: 'unavailable' }> {
  if (!isValidRepo(repo)) return { status: 'unavailable' }
  const segments = normalizeSegments(dir, true)
  if (!segments) return { status: 'unavailable' }
  const cleanDir = segments.join('/')
  const treeish = cleanDir ? `${BRANCH}:${cleanDir}` : BRANCH
  try {
    const response = await fetch(`https://api.github.com/repos/${repo}/git/trees/${encodeURIComponent(treeish)}?recursive=1`, {
      headers: githubHeaders(),
      ...cacheOptions(revalidate),
      signal: AbortSignal.timeout(8_000),
    })
    if (response.status === 404) return { status: 'missing' }
    if (!response.ok) return { status: 'unavailable' }
    const body = (await response.json()) as { tree?: unknown; truncated?: unknown }
    if (!body || typeof body !== 'object' || !Array.isArray(body.tree) || body.truncated) {
      return { status: 'unavailable' }
    }
    const paths: string[] = []
    for (const entry of body.tree) {
      if (!entry || typeof entry !== 'object') return { status: 'unavailable' }
      const entryPath = (entry as { path?: unknown }).path
      if (typeof entryPath !== 'string' || !isSafeTreeEntryPath(entryPath)) {
        return { status: 'unavailable' }
      }
      paths.push(entryPath)
    }
    return { status: 'ok', paths }
  } catch {
    return { status: 'unavailable' }
  }
}
