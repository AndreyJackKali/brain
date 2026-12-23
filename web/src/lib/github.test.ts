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

describe("github headers, path normalization, and malformed trees", () => {
  const savedToken = process.env.GITHUB_TOKEN
  afterEach(() => {
    if (savedToken === undefined) delete process.env.GITHUB_TOKEN
    else process.env.GITHUB_TOKEN = savedToken
  })

  it("ignores whitespace-only GITHUB_TOKEN in githubHeaders", () => {
    process.env.GITHUB_TOKEN = "   "
    expect(githubHeaders().authorization).toBeUndefined()
    process.env.GITHUB_TOKEN = "  tok_123  "
    expect(githubHeaders().authorization).toBe("Bearer tok_123")
  })

  it("normalizes slashes, encodes path segments, and refuses traversal or invalid repos in readRaw", async () => {
    const spy = vi.fn<(input: string | URL) => Promise<Response>>(async () => new Response("ok", { status: 200 }))
    vi.stubGlobal("fetch", spy)
    const res = await readRaw("tiny-terminal/diary", "/stats/a#b?c.json", 60)
    expect(res).toEqual({ status: "ok", text: "ok" })
    expect(spy).toHaveBeenCalledTimes(1)
    expect(spy.mock.calls[0][0]).toBe("https://raw.githubusercontent.com/tiny-terminal/diary/main/stats/a%23b%3Fc.json")

    spy.mockClear()
    expect(await readRaw("tiny-terminal/diary", "../secrets", 60)).toEqual({ status: "unavailable" })
    expect(await readRaw("bad repo", "head.json", 60)).toEqual({ status: "unavailable" })
    expect(spy).not.toHaveBeenCalled()
  })

  it("normalizes dir slashes and rejects non-string tree entries in listTree", async () => {
    const spy = vi.fn<(input: string | URL) => Promise<Response>>(async () => Response.json({ tree: [{ path: "2026/11/2026-11-11.jsonl" }], truncated: false }))
    vi.stubGlobal("fetch", spy)
    expect(await listTree("tiny-terminal/diary", "/receipts/", 600)).toEqual({
      status: "ok",
      paths: ["2026/11/2026-11-11.jsonl"],
    })
    expect(spy.mock.calls[0][0]).toBe("https://api.github.com/repos/tiny-terminal/diary/git/trees/main%3Areceipts?recursive=1")

    vi.stubGlobal("fetch", vi.fn(async () => Response.json({ tree: [{ path: 123 }], truncated: false })))
    expect(await listTree("tiny-terminal/diary", "receipts", 600)).toEqual({ status: "unavailable" })
  })
})
