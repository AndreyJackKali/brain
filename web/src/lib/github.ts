/**
 * Reads from public GitHub repositories, server-side and cached (ISR). Every
 * read fails soft: the caller gets a status it can tell apart from content,
 * so "not there" and "GitHub did not answer" never look the same.
 */

export const BRANCH = 'main'

const OWNER_RE = /^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$/
const REPO_NAME_RE = /^[A-Za-z0-9._-]{1,100}$/
const CONTROL_OR_BACKSLASH = /[\x00-\x1f\x7f\\]/

function isValidRepo(repo: string): boolean {
  if (typeof repo !== 'string') return false
  const parts = repo.split('/')
  if (parts.length !== 2) return false
  const [owner, name] = parts
  if (!OWNER_RE.test(owner) || !REPO_NAME_RE.test(name)) return false
  if (name === '.' || name === '..' || /\.git$/i.test(name)) return false
  return true
}

function normalizeSegments(path: string, allowEmpty: boolean): string[] | null {
  if (typeof path !== 'string' || CONTROL_OR_BACKSLASH.test(path)) return null
  const trimmed = path.replace(/^\/+|\/+$/g, '')
  if (!trimmed) return allowEmpty ? [] : null
  const segments = trimmed.split('/')
  for (const seg of segments) {
    if (!seg || seg === '.' || seg === '..') return null
    try {
      const decoded = decodeURIComponent(seg)
      if (decoded === '.' || decoded === '..' || /[\x00-\x1f\x7f/\\]/.test(decoded)) return null
    } catch {
      // Literal '%' in a filename segment is safe because encodeURIComponent re-encodes it.
    }
  }
  return segments
}

function isSafeTreeEntryPath(entryPath: string): boolean {
  if (!entryPath || entryPath.startsWith('/') || entryPath.endsWith('/')) return false
  return normalizeSegments(entryPath, false) !== null
}

function cacheOptions(revalidate: number): { cache: 'no-store' } | { next: { revalidate: number } } {
  if (!Number.isFinite(revalidate) || revalidate <= 0) return { cache: 'no-store' }
  return { next: { revalidate } }
}

export function githubHeaders(): Record<string, string> {
  const headers: Record<string, string> = { accept: 'application/vnd.github+json' }
  const token = process.env.GITHUB_TOKEN?.trim()
  if (token && !/[\s\x00-\x1f\x7f]/.test(token)) headers.authorization = `Bearer ${token}`
  return headers
}

/** A file's text, `missing` on a 404, `unavailable` on anything else (an error, a timeout, a 5xx, a rate limit). */
export type RawRead = { status: 'ok'; text: string } | { status: 'missing' } | { status: 'unavailable' }

export async function readRaw(repo: string, path: string, revalidate: number): Promise<RawRead> {
  if (!isValidRepo(repo)) return { status: 'unavailable' }
  const segments = normalizeSegments(path, false)
  if (!segments) return { status: 'unavailable' }
  const encodedPath = segments.map(encodeURIComponent).join('/')
  try {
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
