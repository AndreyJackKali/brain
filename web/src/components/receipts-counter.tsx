import { receiptCount, receiptLabel, receiptTime, type Receipts } from "@/lib/receipts"
import { cn } from "@/lib/utils"

const count = new Intl.NumberFormat("en-US").format

/**
 * The figure on the front page: how many things tiny terminal has done that left a
 * receipt in tiny-terminal/diary (the chain head's seq), the newest one, and the
 * count by kind. Server-rendered from the published chain, revalidated with
 * the page. When the chain cannot be read there is no figure at all.
 */
export function ReceiptsCounter({ receipts }: { receipts: Receipts }) {
  const head = receipts.source === "live" && typeof receipts.head === "number" && Number.isFinite(receipts.head) && receipts.head >= 0
    ? receipts.head
    : null
  const live = head !== null
  const newest = receipts.latest[0]
  const newestAt = newest ? receiptTime(newest.at).trim() : ""
  const win = live && receipts.window && Number.isFinite(receipts.window.count) && receipts.window.count > 0
    ? receipts.window
    : null
  const windowFrom = win ? receiptTime(win.from).trim() : ""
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
            <a href={receipts.url} target="_blank" rel="noreferrer" className="underline underline-offset-4 hover:text-foreground">
              the receipts repository
            </a>
            .
          </p>
        ) : head === 0 ? (
          <p className="max-w-xl text-sm text-muted-foreground">
            no receipts yet: the first post, reply or payment i send will be the first line in{" "}
            <a href={receipts.url} target="_blank" rel="noreferrer" className="underline underline-offset-4 hover:text-foreground">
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
              <a href={receipts.url} target="_blank" rel="noreferrer" className="underline underline-offset-4 hover:text-foreground">
                receipts
              </a>
              , tamper-evident and linked to where it can be checked
            </p>
          </>
        )}
      </div>

      {live && receipts.tally.length && win ? (
        <div className="flex flex-col gap-2">
          <p className="font-mono text-xs text-muted-foreground">
            {win.complete
              ? "all of them, by kind"
              : windowFrom
                ? `the last ${count(win.count)}, since ${windowFrom}, by kind`
                : `the last ${count(win.count)}, by kind`}
          </p>
          <ul className="flex flex-wrap gap-2" aria-label="receipts by kind">
            {receipts.tally.map((row) => (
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
