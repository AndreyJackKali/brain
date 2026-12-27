import { DIARY_REPO_URL, receiptCount, receiptLabel, receiptTime, type Receipt, type Receipts } from "@/lib/receipts"
import { cn } from "@/lib/utils"

const count = new Intl.NumberFormat("en-US").format
const FALLBACK_RECEIPTS_URL = `${DIARY_REPO_URL}/tree/main/receipts`
const UNSAFE_URL_CHAR = /[\s\u0000-\u001F\u007F-\u009F\u00AD\u061C\u180E\u200B-\u200F\u202A-\u202E\u2060-\u206F\uFEFF]/

function safeReceiptsUrl(raw: unknown): string {
  if (typeof raw !== "string") return FALLBACK_RECEIPTS_URL
  const trimmed = raw.trim()
  if (!trimmed || UNSAFE_URL_CHAR.test(trimmed)) return FALLBACK_RECEIPTS_URL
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
    if (typeof candidate.kind !== "string" || candidate.kind.trim().length === 0) continue
    if (
      typeof candidate.seq !== "number"
      || !Number.isSafeInteger(candidate.seq)
      || candidate.seq <= 0
      || candidate.seq > head
    ) {
      continue
    }
    if (!best || candidate.seq > best.seq) {
      best = candidate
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
    if (!kind) continue
    if (typeof item.count !== "number" || !Number.isSafeInteger(item.count) || item.count <= 0) continue
    merged.set(kind, Math.min(Number.MAX_SAFE_INTEGER, (merged.get(kind) ?? 0) + item.count))
  }
  return Array.from(merged, ([kind, total]) => ({ kind, count: total }))
}

/**
 * The figure on the front page: how many things tiny terminal has done that left a
 * receipt in tiny-terminal/diary (the chain head's seq), the newest one, and the
 * count by kind. Server-rendered from the published chain, revalidated with
 * the page. When the chain cannot be read there is no figure at all.
 */
export function ReceiptsCounter({ receipts }: { receipts: Receipts }) {
  const head =
    receipts.source === "live"
    && typeof receipts.head === "number"
    && Number.isSafeInteger(receipts.head)
    && receipts.head >= 0
      ? receipts.head
      : null
  const live = head !== null
  const repoUrl = safeReceiptsUrl(receipts.url)
  const newest = pickNewestReceipt(receipts.latest, head)
  const newestAt = newest && typeof newest.at === "string" ? receiptTime(newest.at).trim() : ""
  const win =
    live
    && head > 0
    && receipts.window
    && typeof receipts.window.count === "number"
    && Number.isSafeInteger(receipts.window.count)
    && receipts.window.count > 0
      ? receipts.window
      : null
  const windowFrom = win && typeof win.from === "string" ? receiptTime(win.from).trim() : ""
  const tally = coalesceTally(receipts.tally)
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
