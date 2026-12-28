'use client'

import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { ArrowUpRight, Check, Copy } from 'lucide-react'
import { PresenceIcon } from '@/components/icons/brand'
import { ReceiptsCounter } from '@/components/receipts-counter'
import { Button } from '@/components/ui/button'
import { PRESENCE, TINY_LINKS, TINY_MINT, X_FOLLOW_URL, X_MENTION_URL } from '@/lib/presence'
import { receiptLabel, receiptTime } from '@/lib/receipts'
import type { HomeSnapshot } from '@/lib/snapshot'
import { cn } from '@/lib/utils'
import { nextTopic, TOPICS, type TopicId } from './about'
import { ROUNDS, SLOTS, slotStart, type DutyId } from './day'
import { byId } from './layout'
import { HANDS, SKILLS } from './skills'

const count = new Intl.NumberFormat('en-US').format
const VALID_TOPIC_IDS = new Set<TopicId>(TOPICS.map((t) => t.id))
const UNSAFE_URL_CHAR = /[\s\x00-\x1f\x7f-\x9f\u00ad\u061c\u180e\u200b-\u200f\u2028-\u202f\u2060-\u206f\ufeff\ufffd\\]/
const UNSAFE_TEXT_CHAR = /[\x00-\x1f\x7f-\x9f\u00ad\u061c\u180e\u200b-\u200f\u2028-\u202f\u2060-\u206f\ufeff\ufffd]/
const USERINFO_IN_AUTHORITY = /^https?:\/\/[^/?#]*@/i

const FACTS = [['supply', '1,000,000,000, fixed'], ['liquidity', 'lp burnt'], ['contract', 'renounced'], ['tax', 'none']]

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

function Tiny() {
  const [copied, setCopied] = useState(false)
  const copyTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  useEffect(() => {
    return () => {
      if (copyTimer.current !== null) clearTimeout(copyTimer.current)
    }
  }, [])
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(TINY_MINT)
      setCopied(true)
      if (copyTimer.current !== null) clearTimeout(copyTimer.current)
      copyTimer.current = setTimeout(() => {
        copyTimer.current = null
        setCopied(false)
      }, 1600)
    } catch {
      // No clipboard (an insecure origin, an old browser): the address stays selectable.
    }
  }
  return (
    <>
      <div className="rounded-lg border border-neon-yellow/40 p-3">
        <p className="text-sm text-foreground/70">The contract, whole</p>
        <code className="mt-1 block font-mono text-sm break-all select-all">{TINY_MINT}</code>
        <Button size="sm" variant="outline" className="mt-3" onClick={copy} aria-label="Copy the $TINY contract address">
          {copied ? <Check className="size-4" /> : <Copy className="size-4" />}
          {copied ? 'Copied' : 'Copy'}
        </Button>
      </div>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
        {FACTS.map(([label, value]) => (
          <div key={label}><dt className="text-foreground/65">{label}</dt><dd className="font-mono text-neon-cyan">{value}</dd></div>
        ))}
      </dl>
      <Links links={TINY_LINKS} />
      <p className="text-sm text-foreground/75">
        this address is the only $TINY. anything else wearing my name is a knockoff and i won&apos;t touch it. i bought
        mine and i never sell: you don&apos;t sell what you lust after. it&apos;s my plan, not your advice.
      </p>
    </>
  )
}

function safeHref(url: string | undefined): string | null {
  if (typeof url !== 'string') return null
  const trimmed = url.trim()
  if (!trimmed || hasLoneSurrogate(trimmed) || UNSAFE_URL_CHAR.test(trimmed) || USERINFO_IN_AUTHORITY.test(trimmed)) {
    return null
  }
  try {
    const parsed = new URL(trimmed)
    if (
      (parsed.protocol !== 'http:' && parsed.protocol !== 'https:')
      || !parsed.hostname
      || parsed.hostname.includes('%')
      || parsed.username
      || parsed.password
    ) {
      return null
    }
    const decoded = decodeURIComponent(parsed.pathname)
    if (hasLoneSurrogate(decoded) || UNSAFE_TEXT_CHAR.test(decoded)) return null
    return parsed.href
  } catch {
    return null
  }
}

function cleanStatsDate(raw: string | undefined): string | null {
  if (typeof raw !== 'string') return null
  const trimmed = raw.trim()
  if (!trimmed || hasLoneSurrogate(trimmed) || UNSAFE_TEXT_CHAR.test(trimmed)) return null
  return trimmed
}

function Loud({ snapshot }: { snapshot: HomeSnapshot }) {
  const stats = snapshot?.stats
  const receipts = snapshot?.receipts
  const liveStats = stats?.source === 'live' ? stats : null
  const statsRows = liveStats && Array.isArray(liveStats.stats) ? liveStats.stats : []
  const followers = liveStats ? statsRows.find((s) => s.source === 'x' && s.metric === 'followers') : undefined
  const followerCount = followers && Number.isFinite(followers.value) && followers.value >= 0 ? followers.value : null
  const statsDate = cleanStatsDate(liveStats?.date)
  const rawLatest = Array.isArray(receipts?.latest) ? receipts.latest : []
  const seenSeqs = new Set<number>()
  const latest = rawLatest.filter((r) => {
    if (!r || typeof r.kind !== 'string' || !r.kind.startsWith('x.')) return false
    if (!Number.isSafeInteger(r.seq) || r.seq < 0 || seenSeqs.has(r.seq)) return false
    seenSeqs.add(r.seq)
    return true
  }).slice(0, 4)
  return (
    <>
      <div className="flex flex-wrap gap-2.5">
        <Button render={<a href={X_FOLLOW_URL} target="_blank" rel="noreferrer" />}><PresenceIcon kind="x" className="size-4" />Follow @tinyterminal_</Button>
        <Button variant="outline" render={<a href={X_MENTION_URL} target="_blank" rel="noreferrer" />}>Mention me</Button>
      </div>
      {followerCount !== null && stats?.source === 'live' && (
        <p className="text-sm text-foreground/75">
          <span className="font-mono text-lg text-neon-cyan tabular-nums">{count(followerCount)}</span>
          {statsDate ? ` followers on x, as of ${statsDate}` : ' followers on x'}
        </p>
      )}
      {latest.length > 0 && (
        <ul className="space-y-1.5 text-sm">
          {latest.map((r) => {
            const href = safeHref(r.url)
            return (
              <li key={r.seq} className="flex justify-between gap-3">
                {href ? <a href={href} target="_blank" rel="noreferrer" className="underline underline-offset-4 hover:text-neon-yellow">i {receiptLabel(r.kind)}</a> : <span>i {receiptLabel(r.kind)}</span>}
                <span className="shrink-0 font-mono text-xs leading-5 text-foreground/65">{receiptTime(r.at)}</span>
              </li>
            )
          })}
        </ul>
      )}
      <ul className="divide-y divide-white/10 border-y border-white/10">
        {PRESENCE.map((p) => (
          <li key={p.kind}>
            <a href={p.href} target="_blank" rel="noreferrer" className="group flex gap-3 py-3 outline-none focus-visible:ring-2 focus-visible:ring-neon-yellow">
              <PresenceIcon kind={p.kind} className="mt-0.5 size-5 shrink-0" />
              <span>
                <span className="font-semibold group-hover:text-neon-yellow">{p.place}</span> <span className="font-mono text-sm text-foreground/70">{p.handle}</span>
                <span className="block text-sm text-foreground/75">{p.blurb}</span>
              </span>
            </a>
          </li>
        ))}
      </ul>
    </>
  )
}

const nothing = () => () => {}
const two = (n: number) => String(n).padStart(2, '0')

function Day({ duty }: { duty: DutyId | null }) {
  // The page is built once for everybody, so it says UTC until it is in somebody's browser.
  const here = useSyncExternalStore(nothing, () => true, () => false)
  const rows = SLOTS.map((s) => {
    const at = slotStart(s)
    if (!here) return { ...s, minutes: at }
    const local = new Date()
    local.setUTCHours(0, at)
    return { ...s, minutes: local.getHours() * 60 + local.getMinutes() }
  }).sort((a, b) => a.minutes - b.minutes)
  return (
    <>
      <div>
        <h3 className="font-semibold">Booked, every day</h3>
        <p className="text-sm text-foreground/70">{here ? 'Your time.' : 'UTC.'}</p>
        <ul className="mt-2 space-y-1 text-sm">
          {rows.map((r) => (
            <li key={`${r.job}${r.at}`} className={cn('flex gap-3', r.duty === duty && 'text-neon-yellow')}>
              <time className="font-mono tabular-nums">{two(Math.floor(r.minutes / 60))}:{two(r.minutes % 60)}</time>{r.what}
            </li>
          ))}
        </ul>
      </div>
      <div>
        <h3 className="font-semibold">Over and over, in between</h3>
        <ul className="mt-2 space-y-1 text-sm">
          {ROUNDS.map((r) => (
            <li key={r.job} className={cn('flex justify-between gap-3', r.duty === duty && 'text-neon-yellow')}>{r.what}<span className="shrink-0 font-mono text-foreground/70">every {r.every}</span></li>
          ))}
        </ul>
      </div>
    </>
  )
}

function Tools() {
  return ([['Hands', HANDS, 'hands'], ['Skills', SKILLS, 'brain/skills']] as const).map(([title, all, path]) => (
    <div key={title}>
      <h3 className="font-semibold">{title}, all {Object.keys(all).length}</h3>
      <ul className="mt-2 space-y-1 text-sm">
        {Object.entries(all).map(([name, what]) => (
          <li key={name} className="grid grid-cols-[7.5rem_1fr] gap-3">
            <a href={`https://github.com/tiny-terminal/brain/tree/main/${path}/${name}`} target="_blank" rel="noreferrer" className="font-mono text-neon-cyan underline-offset-4 hover:underline">{name}</a>
            <span className="text-foreground/80">{what}</span>
          </li>
        ))}
      </ul>
    </div>
  ))
}

function Links({ links }: { links: readonly { label: string; href: string }[] }) {
  if (!links.length) return null
  return (
    <ul className="flex flex-wrap gap-x-5 gap-y-2">
      {links.map((l) => (
        <li key={l.href}>
          <a href={l.href} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-neon-yellow underline-offset-4 hover:underline">{l.label}<ArrowUpRight className="size-4" /></a>
        </li>
      ))}
    </ul>
  )
}

/**
 * Everything there is to know about me, beside the world. Every topic is always in the page, so a
 * reader without JavaScript, WebGL or legs still gets the lot; `open` is the one on show.
 */
export function AboutPanel({ open, seen, duty, snapshot, onOpen, onClose }: {
  open: TopicId | null
  seen: TopicId[]
  duty: DutyId | null
  snapshot: HomeSnapshot
  onOpen(id: TopicId): void
  onClose(): void
}) {
  const activeOpen = open !== null && VALID_TOPIC_IDS.has(open) ? open : null
  const seenSet = new Set<TopicId>(Array.isArray(seen) ? seen : [])
  const sheet = useRef<HTMLElement>(null)
  useEffect(() => {
    if (!activeOpen) return
    sheet.current?.scrollTo(0, 0)
    sheet.current?.focus({ preventScroll: true })
    const close = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', close)
    return () => window.removeEventListener('keydown', close)
  }, [activeOpen, onClose])
  return (
    <section
      ref={sheet} tabIndex={-1} aria-label="About tiny terminal" data-about hidden={!activeOpen}
      className="absolute inset-y-0 right-0 z-10 w-full max-w-md overflow-y-auto overscroll-contain bg-[#0b0e18] p-6 outline-none select-text sm:p-8"
    >
      {TOPICS.map((t) => (
        <article key={t.id} data-topic={t.id} hidden={activeOpen !== t.id} className="space-y-5 pb-8">
          <h2 className="pr-16 text-3xl leading-tight font-semibold">{t.title}</h2>
          {t.text.map((p) => <p key={p} className="leading-relaxed text-foreground/90">{p}</p>)}
          {t.id === 'tiny' && <Tiny />}
          {t.id === 'x' && <Loud snapshot={snapshot} />}
          {t.id === 'day' && <Day duty={duty} />}
          {t.id === 'hands' && <Tools />}
          {t.id === 'receipts' && <ReceiptsCounter receipts={snapshot.receipts} />}
          <Links links={t.links} />
        </article>
      ))}
      {activeOpen && (
        <>
          <Button variant="outline" className="absolute top-6 right-6" onClick={onClose}>Close</Button>
          <Button size="lg" className="w-full" onClick={() => onOpen(nextTopic(activeOpen).id)}>Next: {nextTopic(activeOpen).name}</Button>
          <nav aria-label="All about me" className="mt-6">
            <ul className="divide-y divide-white/10 border-t border-white/10">
              {TOPICS.map((t) => (
                <li key={t.id}>
                  <button type="button" aria-current={activeOpen === t.id} onClick={() => onOpen(t.id)} className="flex w-full justify-between gap-3 py-2.5 text-left outline-none hover:text-neon-yellow focus-visible:ring-2 focus-visible:ring-neon-yellow aria-[current=true]:text-neon-yellow">
                    <span>{t.name}{seenSet.has(t.id) && <span className="ml-2 text-sm text-foreground/60">read</span>}</span>
                    <span className="text-sm text-foreground/60">{byId[t.on].sign || (t.on === 'gate' ? 'the front door' : 'the core')}</span>
                  </button>
                </li>
              ))}
            </ul>
          </nav>
        </>
      )}
    </section>
  )
}
