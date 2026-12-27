import { describe, expect, it } from "vitest"
import { DIARY_REPO_URL, parseReceipts, receiptCount, receiptLabel, receiptUrl } from "./receipts"

const SIGNATURE = "5".repeat(40) + "abcdefghijkmnopqrstuvwxyzABCDEFGH"

// Every kind bin/lib/receipts.py publishes (its `gather`).
const PUBLISHED = [
  "x.post", "x.reply", "x.quote", "x.thread", "x.like",
  "moltbook.post", "moltbook.comment", "moltbook.upvote", "moltbook.follow", "moltbook.subscribe",
  "github.create-repo", "github.push", "github.open-pr", "github.comment", "github.fork",
  "build.shipped", "wallet.paid", "wallet.bought", "bounty.opened", "bounty.picked",
  "giveaway.published", "mail.sent", "telegram.sent",
]

describe("the kinds the publisher writes", () => {
  it("has words for every one of them, never the raw kind", () => {
    for (const kind of PUBLISHED) {
      expect(receiptLabel(kind), kind).not.toBe(kind)
      expect(receiptCount(kind, 2), kind).not.toContain(kind)
    }
    expect(receiptLabel("x.thread")).toBe("added to a thread on x")
    expect(receiptCount("x.thread", 1)).toBe("1 thread post on x")
    expect(receiptCount("wallet.bought", 3)).toBe("3 $TINY buys")
  })

  it("links the rest of a thread to its post on x", () => {
    expect(receiptUrl("x.thread", { id: "2120505677848174620" })).toBe("https://x.com/i/status/2120505677848174620")
    expect(receiptUrl("x.thread", { id: "javascript:alert(1)" })).toBeUndefined()
  })

  it("links a $TINY buy to Solscan on its own cluster, like a payment", () => {
    const ref = { signature: SIGNATURE, usdc_raw: 5_000_000, mint: "2AF7CqwieUjUPALL7icuZtL3X7wENdjUjGBMmfV2pump" }
    expect(receiptUrl("wallet.bought", { ...ref, cluster: "mainnet" })).toBe(`https://solscan.io/tx/${SIGNATURE}`)
    expect(receiptUrl("wallet.bought", { ...ref, cluster: "devnet" })).toBe(`https://solscan.io/tx/${SIGNATURE}?cluster=devnet`)
    expect(receiptUrl("wallet.bought", { ...ref, cluster: "moonnet" })).toBeUndefined()
  })

  it("links a giveaway round to the history of its file in the diary", () => {
    const ref = { id: 3, status: "drawn", sha256: "a".repeat(64) }
    expect(receiptUrl("giveaway.published", ref)).toBe(`${DIARY_REPO_URL}/commits/main/giveaways/drop-3.json`)
    for (const id of [0, -1, 1.5, "3", "../head"]) {
      expect(receiptUrl("giveaway.published", { ...ref, id })).toBeUndefined()
    }
  })

  it("carries the link through a published line", () => {
    const line = '{"at":"2026-12-03T10:00:01Z","commit":"aa","kind":"x.thread","prev":"bb","ref":{"id":"2120505677848174621"},"seq":7}'
    expect(parseReceipts(line)[0].url).toBe("https://x.com/i/status/2120505677848174621")
  })
})
