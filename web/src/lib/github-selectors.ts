import { BRANCH, type RawRead } from './github'

const OWNER_RE = /^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$/
const REPO_NAME_RE = /^[A-Za-z0-9._-]{1,100}$/
const UNSAFE_CHAR = /[\x00-\x1f\x7f-\x9f\\\u00ad\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]/

export interface NormalizedRepoSlug {
  readonly owner: string
  readonly name: string
  readonly slug: string
}

function hasTraversalAfterDecode(segment: string): boolean {
  let cur = segment
  for (let depth = 0; depth < 3 && cur.includes('%'); depth += 1) {
    try {
      const dec = decodeURIComponent(cur)
      if (dec === '.' || dec === '..' || dec.includes('/') || UNSAFE_CHAR.test(dec)) {
        return true
      }
      if (dec === cur) break
      cur = dec
    } catch {
      break
    }
  }
  return false
}

export function parseGitHubRepoSlug(raw: unknown): NormalizedRepoSlug | null {
  if (typeof raw !== 'string' || UNSAFE_CHAR.test(raw)) return null
  const trimmed = raw.trim()
  const parts = trimmed.split('/')
  if (parts.length !== 2) return null
  const [owner, name] = parts
  if (!OWNER_RE.test(owner) || !REPO_NAME_RE.test(name)) return null
  if (name === '.' || name === '..' || /\.git$/i.test(name)) return null
  return Object.freeze({ owner, name, slug: `${owner}/${name}` })
}

export function normalizeGitHubContentPath(rawPath: unknown): readonly string[] | null {
  if (typeof rawPath !== 'string' || UNSAFE_CHAR.test(rawPath)) return null
  const trimmed = rawPath.trim().replace(/^\/+|\/+$/g, '')
  if (!trimmed) return null
  const segments = trimmed.split('/')
  for (const seg of segments) {
    if (!seg || seg === '.' || seg === '..' || hasTraversalAfterDecode(seg)) {
      return null
    }
  }
  return Object.freeze([...segments])
}

export function buildRawGitHubFileUrl(rawRepo: unknown, rawPath: unknown, branch = BRANCH): string | null {
  const repo = parseGitHubRepoSlug(rawRepo)
  const segments = normalizeGitHubContentPath(rawPath)
  if (!repo || !segments || typeof branch !== 'string' || !branch.trim() || UNSAFE_CHAR.test(branch)) {
    return null
  }
  const cleanBranch = branch.trim()
  if (cleanBranch.includes('/') || cleanBranch === '.' || cleanBranch === '..') return null
  const encodedPath = segments.map((seg) => encodeURIComponent(seg)).join('/')
  return `https://raw.githubusercontent.com/${repo.slug}/${encodeURIComponent(cleanBranch)}/${encodedPath}`
}

export function unwrapRawReadText(read: RawRead | null | undefined): string | undefined {
  if (!read || typeof read !== 'object' || read.status !== 'ok' || typeof read.text !== 'string') {
    return undefined
  }
  return read.text
}

export function isTerminalMissingRead(read: RawRead | null | undefined): boolean {
  return Boolean(read && typeof read === 'object' && read.status === 'missing')
}
