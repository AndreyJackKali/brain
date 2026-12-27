import { afterEach, describe, expect, it, vi } from "vitest"
import { githubHeaders, listTree, readRaw } from "./github"

afterEach(() => vi.unstubAllGlobals())

describe("listTree", () => {
  it("lists the paths of a complete tree", async () => {
    vi.stubGlobal("fetch", async () =>
      Response.json({ tree: [{ path: "2026/11/2026-11-11.jsonl" }], truncated: false }),
    )
    expect(await listTree("tiny-terminal/diary", "receipts", 600)).toEqual({
      status: "ok",
      paths: ["2026/11/2026-11-11.jsonl"],
    })
  })

  it("calls a truncated tree unavailable instead of listing part of it as the whole", async () => {
    vi.stubGlobal("fetch", async () =>
      Response.json({ tree: [{ path: "2026/01/2026-01-01.jsonl" }], truncated: true }),
    )
    expect(await listTree("tiny-terminal/diary", "receipts", 600)).toEqual({ status: "unavailable" })
  })
})

describe("github headers, repo/path hardening, and malformed trees", () => {
  const savedToken = process.env.GITHUB_TOKEN
  afterEach(() => {
    if (savedToken === undefined) delete process.env.GITHUB_TOKEN
    else process.env.GITHUB_TOKEN = savedToken
  })

  it("ignores whitespace-only or control/space-tainted GITHUB_TOKEN in githubHeaders", () => {
    process.env.GITHUB_TOKEN = "   "
    expect(githubHeaders().authorization).toBeUndefined()
    process.env.GITHUB_TOKEN = "tok_123\r\nX-Injected: 1"
    expect(githubHeaders().authorization).toBeUndefined()
    process.env.GITHUB_TOKEN = "tok 123"
    expect(githubHeaders().authorization).toBeUndefined()
    process.env.GITHUB_TOKEN = "  tok_123  "
    expect(githubHeaders().authorization).toBe("Bearer tok_123")
  })

  it("normalizes slashes, encodes path segments, and refuses dot/.git repos, encoded traversal, or control chars in readRaw", async () => {
    const spy = vi.fn<(input: string | URL) => Promise<Response>>(async () => new Response("ok", { status: 200 }))
    vi.stubGlobal("fetch", spy)
    const res = await readRaw("tiny-terminal/diary", "/stats/a#b?c.json", 60)
    expect(res).toEqual({ status: "ok", text: "ok" })
    expect(spy).toHaveBeenCalledTimes(1)
    expect(spy.mock.calls[0][0]).toBe("https://raw.githubusercontent.com/tiny-terminal/diary/main/stats/a%23b%3Fc.json")

    spy.mockClear()
    for (const [badRepo, badPath] of [
      ["tiny-terminal/diary", "../secrets"],
      ["tiny-terminal/diary", "%2e%2e/secrets"],
      ["tiny-terminal/diary", "stats\\latest.json"],
      ["tiny-terminal/diary", "stats/latest\x00.json"],
      ["tiny-terminal/..", "head.json"],
      ["tiny-terminal/.", "head.json"],
      ["tiny-terminal/diary.git", "head.json"],
      ["tiny-terminal/diary.GIT", "head.json"],
      ["bad-/diary", "head.json"],
      ["bad--owner/diary", "head.json"],
      ["bad repo", "head.json"],
    ] as const) {
      expect(await readRaw(badRepo, badPath, 60), `${badRepo}:${badPath}`).toEqual({ status: "unavailable" })
    }
    expect(spy).not.toHaveBeenCalled()
  })

  it("normalizes dir slashes and rejects non-string or unsafe tree entry paths in listTree", async () => {
    const spy = vi.fn<(input: string | URL) => Promise<Response>>(
      async () => Response.json({ tree: [{ path: "2026/11/2026-11-11.jsonl" }], truncated: false }),
    )
    vi.stubGlobal("fetch", spy)
    expect(await listTree("tiny-terminal/diary", "/receipts/", 600)).toEqual({
      status: "ok",
      paths: ["2026/11/2026-11-11.jsonl"],
    })
    expect(spy.mock.calls[0][0]).toBe("https://api.github.com/repos/tiny-terminal/diary/git/trees/main%3Areceipts?recursive=1")

    for (const badTree of [
      [{ path: 123 }],
      [{ path: "" }],
      [{ path: "../escape.jsonl" }],
      [{ path: "/abs.jsonl" }],
      [{ path: "2026\\11.jsonl" }],
    ]) {
      vi.stubGlobal("fetch", vi.fn(async () => Response.json({ tree: badTree, truncated: false })))
      expect(await listTree("tiny-terminal/diary", "receipts", 600)).toEqual({ status: "unavailable" })
    }
  })
})
