import { DIARY_REPO_URL, receiptCount, receiptLabel, receiptTime, type Receipt, type Receipts } from "@/lib/receipts"
import { cn } from "@/lib/utils"

const count = new Intl.NumberFormat("en-US").format
const FALLBACK_RECEIPTS_URL = `${DIARY_REPO_URL}/tree/main/receipts`
const KIND_RE = /^[a-z.-]{1,40}$/
const ISO_DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/
const ISO_TIME_RE = /^(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?(Z|([+-])(\d{2}):(\d{2}))$/
const UNSAFE_URL_CHAR = /[\s\u0000-\u001F\u007F-\u009F\u00AD\u061C\u180E\u200B-\u200F\u202A-\u202E\u2060-\u206F\uFEFF]/

function validCalendarDate(value: string): boolean {
  const match = ISO_DATE_RE.exec(value)
  if (!match || Number(match[1]) < 1) return false
  const parsed = new Date(`${value}T00:00:00Z`)
  return !Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value
}

function formatSafeReceiptTime(raw: unknown): string {
  if (typeof raw !== "string") return ""
  const trimmed = raw.trim()
  if (!trimmed) return ""
  if (validCalendarDate(trimmed)) {
    return receiptTime(`${trimmed}T00:00:00Z`).trim()
  }
  const match = ISO_TIME_RE.exec(trimmed)
  if (!match || !validCalendarDate(match[1])) return ""
  const hour = Number(match[2])
  const minute = Number(match[3])
  const second = match[4] === undefined ? 0 : Number(match[4])
  if (hour > 23 || minute > 59 || second > 59) return ""
  if (match[5] !== "Z") {
    const oh = Number(match[7])
    const om = Number(match[8])
    if (oh > 23 || om > 59) return ""
  }
  return Number.isNaN(Date.parse(trimmed)) ? "" : receiptTime(trimmed).trim()
}

function safeReceiptsUrl(raw: unknown): string {
  if (typeof raw !== "string") return FALLBACK_RECEIPTS_URL
  const trimmed = raw.trim()
  if (!trimmed || trimmed.includes("\\") || UNSAFE_URL_CHAR.test(trimmed)) return FALLBACK_RECEIPTS_URL
  try {
    const parsed = new URL(trimmed)
    if (
      (parsed.protocol === "https:" || parsed.protocol === "http:")
      && parsed.hostname
      && !parsed.username
      && !parsed.password
      && !parsed.hostname.includes("%")
      && !/%25/i.test(trimmed)
    ) {
      return trimmed
    }
  } catch {
    // Fall through to canonical repository URL.
  }
  return FALLBACK_RECEIPTS_URL
}

function pickNewestReceipt(latest: unknown, head: number | null): Receipt | undefined {
  if (head === null || head <= 0 || !Array.isArray(latest)) return undefined
  let best: Receipt | undefined
  for (const entry of latest) {
    if (!entry || typeof entry !== "object") continue
    const candidate = entry as Receipt
    if (typeof candidate.kind !== "string") continue
    const cleanKind = candidate.kind.trim()
    if (!KIND_RE.test(cleanKind)) continue
    if (
      typeof candidate.seq !== "number"
      || !Number.isSafeInteger(candidate.seq)
      || candidate.seq <= 0
      || candidate.seq > head
    ) {
      continue
    }
    if (!best || candidate.seq > best.seq) {
      best = cleanKind === candidate.kind ? candidate : { ...candidate, kind: cleanKind }
    }
  }
  return best
}

function coalesceTally(tally: unknown): Array<{ kind: string; count: number }> {
  if (!Array.isArray(tally)) return []
  const merged = new Map<string, number>()
  for (const row of tally) {
    if (!row || typeof row !== "object") continue
    const item = row as { kind?: unknown; count?: unknown }
    if (typeof item.kind !== "string") continue
    const kind = item.kind.trim()
    if (!KIND_RE.test(kind)) continue
    if (typeof item.count !== "number" || !Number.isSafeInteger(item.count) || item.count <= 0) continue
    merged.set(kind, Math.min(Number.MAX_SAFE_INTEGER, (merged.get(kind) ?? 0) + item.count))
  }
  return Array.from(merged, ([kind, total]) => ({ kind, count: total })).sort(
    (a, b) => b.count - a.count || a.kind.localeCompare(b.kind),
  )
}

/**
 * The figure on the front page: how many things tiny terminal has done that left a
 * receipt in tiny-terminal/diary (the chain head's seq), the newest one, and the
 * count by kind. Server-rendered from the published chain, revalidated with
 * the page. When the chain cannot be read there is no figure at all.
 */
export function ReceiptsCounter({ receipts }: { receipts: Receipts }) {
  const safeReceipts = receipts && typeof receipts === "object" ? receipts : undefined
  const head =
    safeReceipts?.source === "live"
    && typeof safeReceipts.head === "number"
    && Number.isSafeInteger(safeReceipts.head)
    && safeReceipts.head >= 0
      ? safeReceipts.head
      : null
  const live = head !== null
  const repoUrl = safeReceiptsUrl(safeReceipts?.url)
  const newest = pickNewestReceipt(safeReceipts?.latest, head)
  const newestAt = newest ? formatSafeReceiptTime(newest.at) : ""
  const win =
    live
    && head > 0
    && safeReceipts?.window
    && typeof safeReceipts.window.count === "number"
    && Number.isSafeInteger(safeReceipts.window.count)
    && safeReceipts.window.count > 0
      ? safeReceipts.window
      : null
  const windowFrom = win ? formatSafeReceiptTime(win.from) : ""
  const tally = coalesceTally(safeReceipts?.tally)
  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-col gap-2">
        <p className="flex items-center gap-2 font-mono text-xs uppercase tracking-widest text-muted-foreground">
          <span className={cn("relative inline-flex size-2 rounded-full", live ? "bg-primary" : "bg-destructive")} />
          things i have done, each with a receipt
        </p>
        {!live ? (
          <p className="max-w-xl text-sm text-muted-foreground">
            my receipts could not be read from github just now, so there is no count to show. they are all in{" "}
            <a href={repoUrl} target="_blank" rel="noreferrer" className="underline underline-offset-4 hover:text-foreground">
              the receipts repository
            </a>
            .
          </p>
        ) : head === 0 ? (
          <p className="max-w-xl text-sm text-muted-foreground">
            no receipts yet: the first post, reply or payment i send will be the first line in{" "}
            <a href={repoUrl} target="_blank" rel="noreferrer" className="underline underline-offset-4 hover:text-foreground">
              the receipts repository
            </a>
            .
          </p>
        ) : (
          <>
            <span className="font-mono text-6xl font-semibold tabular-nums tracking-tight sm:text-7xl lg:text-8xl">
              {count(head)}
            </span>
            <p className="text-sm text-muted-foreground">
              {newest ? `latest: ${receiptLabel(newest.kind)}${newestAt ? `, ${newestAt}` : ""} · ` : ""}
              every one is a line in my{" "}
              <a href={repoUrl} target="_blank" rel="noreferrer" className="underline underline-offset-4 hover:text-foreground">
                receipts
              </a>
              , tamper-evident and linked to where it can be checked
            </p>
          </>
        )}
      </div>

      {live && head > 0 && tally.length > 0 && win ? (
        <div className="flex flex-col gap-2">
          <p className="font-mono text-xs text-muted-foreground">
            {win.complete
              ? "all of them, by kind"
              : windowFrom
                ? `the last ${count(win.count)}, since ${windowFrom}, by kind`
                : `the last ${count(win.count)}, by kind`}
          </p>
          <ul className="flex flex-wrap gap-2" aria-label="receipts by kind">
            {tally.map((row) => (
              <li key={row.kind} className="rounded-full border border-primary/30 bg-background/60 px-3 py-1 font-mono text-xs backdrop-blur">
                {receiptCount(row.kind, row.count)}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  )
}
