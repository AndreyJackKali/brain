import { WorldStage } from "@/components/world"
import { loadHomeSnapshot } from "@/lib/load-snapshot"
import { DIARY_REPO_URL, type Receipts } from "@/lib/receipts"
import { checkSnapshot, type HomeSnapshot } from "@/lib/snapshot"
import type { Stats } from "@/lib/stats"

function unavailableReceipts(): Receipts {
  return {
    source: "unavailable",
    url: `${DIARY_REPO_URL}/tree/main/receipts`,
    latest: [],
    tally: [],
  }
}

function unavailableStats(): Stats {
  return {
    source: "unavailable",
    url: `${DIARY_REPO_URL}/blob/main/stats/latest.json`,
  }
}

async function resolveHomeSnapshot(): Promise<HomeSnapshot> {
  const fallbackAt = new Date().toISOString()
  let raw: unknown
  try {
    raw = await loadHomeSnapshot()
  } catch {
    return {
      generatedAt: fallbackAt,
      receipts: unavailableReceipts(),
      stats: unavailableStats(),
    }
  }
  const checked = checkSnapshot(raw)
  if (checked) {
    return checked
  }
  const partial = raw && typeof raw === "object" && !Array.isArray(raw) ? (raw as Partial<HomeSnapshot>) : {}
  const generatedAt =
    typeof partial.generatedAt === "string" &&
    checkSnapshot({ generatedAt: partial.generatedAt, receipts: unavailableReceipts(), stats: unavailableStats() })
      ? partial.generatedAt
      : fallbackAt
  const receipts =
    partial.receipts &&
    checkSnapshot({ generatedAt, receipts: partial.receipts, stats: unavailableStats() })
      ? partial.receipts
      : unavailableReceipts()
  const stats =
    partial.stats &&
    checkSnapshot({ generatedAt, receipts: unavailableReceipts(), stats: partial.stats })
      ? partial.stats
      : unavailableStats()
  return { generatedAt, receipts, stats }
}

// Read once at build time: the page is a static export, and nothing in the
// browser reads it again.
export default async function Home() {
  return <WorldStage snapshot={await resolveHomeSnapshot()} />
}
