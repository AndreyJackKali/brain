import { readFileSync, statSync } from "node:fs";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { engineFile } from "../../src/memory/engine.js";
import { memoryHttp } from "../../src/memory/index.js";
import { DEFAULT_SCOPE, LettaClient, nanos, searchable } from "../../src/memory/letta.js";
import { FAKE_KEY, startTestCore, type TestCore } from "../helpers.js";
import { FakeLettaServer } from "../plugins/fake-letta.js";

let t: TestCore;
let letta: FakeLettaServer;
beforeEach(async () => {
  letta = new FakeLettaServer();
  await letta.start();
  t = await startTestCore();
});
afterEach(async () => {
  memoryHttp.fetch = undefined;
  await t.core.stop();
  await letta.stop();
});

const ok = async (method: string, params: Record<string, unknown>): Promise<Record<string, unknown>> => {
  const r = await t.rpc(method, params);
  if (r.error) throw new Error(`${method}: ${r.error.message}`);
  return r.result as Record<string, unknown>;
};
const configure = async () => {
  letta.password = "letta-key-fake";
  return ok("memory_engine_set", { engine: "letta", endpoint: letta.url, api_key: "letta-key-fake" });
};
const learnings = { kinds: ["learning"] };
const list = async (params: Record<string, unknown> = {}) =>
  (await ok("memory_items_list", { limit: 50, preview: true, filter: learnings, ...params })) as { items: { id: string; text: string; meta: { observed_at: string } }[]; next_cursor: string | null };
const texts = async () => (await list()).items.map((i) => i.text);

describe("memory_engine_set", () => {
  it("answers {status} as bin/spine reads it, makes the memory agent, and seals the key at rest", async () => {
    expect(await configure()).toEqual({ status: "ready" });
    const file = engineFile(t.stateDir);
    const raw = readFileSync(file, "utf8");
    expect(raw).not.toContain("letta-key-fake");
    expect(JSON.parse(raw)).toMatchObject({ engine: "letta", endpoint: letta.url, scope: "teeny-learnings", apiKeySealed: expect.stringMatching(/^enc2:/) });
    expect(statSync(file).mode & 0o777).toBe(0o600);
    expect(JSON.stringify(letta.seen)).not.toContain(FAKE_KEY);
    expect(letta.agents).toHaveLength(1);
    // it holds passages and nothing else: no tools, and no model anyone answers for
    expect(letta.agents[0]?.body).toMatchObject({ name: "teeny-learnings", include_base_tools: false, embedding_config: { embedding_model: "venice-embed-1" }, llm_config: { model_endpoint: "http://127.0.0.1:9/v1" } });
  });

  it("finds the agent again on the next boot instead of making another", async () => {
    await configure();
    await ok("memory_learn", { text: "kept over a boot" });
    await configure();
    expect(letta.agents).toHaveLength(1);
    expect(await texts()).toEqual(["kept over a boot"]);
  });

  it("keeps a key stored earlier when a boot gives none, and works without one", async () => {
    await configure();
    expect(await ok("memory_engine_set", { engine: "letta", endpoint: letta.url })).toEqual({ status: "ready" });
    expect(letta.seen.at(-1)?.auth).toBe("Bearer letta-key-fake");
    const open = new FakeLettaServer();
    await open.start();
    try {
      // another endpoint never inherits it
      expect(await ok("memory_engine_set", { engine: "letta", endpoint: open.url })).toEqual({ status: "ready" });
      expect(open.seen.every((s) => s.auth === undefined)).toBe(true);
      expect(JSON.parse(readFileSync(engineFile(t.stateDir), "utf8")).apiKeySealed).toBeUndefined();
    } finally {
      await open.stop();
    }
  });

  it("reports unreachable instead of failing a boot: Letta down, or refusing the key", async () => {
    letta.password = "another";
    expect(await ok("memory_engine_set", { engine: "letta", endpoint: letta.url, api_key: "letta-key-fake" })).toEqual({ status: "unreachable" });
    letta.down = true;
    expect(await configure()).toEqual({ status: "unreachable" });
  });

  it("rejects what is not letta, CortexDB included, and what is not a URL", async () => {
    for (const p of [{ engine: "cortexdb", endpoint: "http://127.0.0.1:1" }, { engine: "letta", endpoint: "ftp://x" }, { engine: "letta" }, { engine: "letta", endpoint: "http://127.0.0.1:1", api_key: 5 }]) {
      expect((await t.rpc("memory_engine_set", p)).error?.code, JSON.stringify(p)).toBe(-32602);
    }
  });

  it("refuses a plain-http endpoint that is not on this machine, with or without a key", async () => {
    for (const p of [{ endpoint: "http://letta.test", api_key: "letta-key-fake" }, { endpoint: "http://letta.test" }]) {
      expect((await t.rpc("memory_engine_set", { engine: "letta", ...p })).error?.code).toBe(-32602);
    }
    expect(letta.seen).toEqual([]);
  });
});

describe("memory_learn, memory_items_list, memory_forget", () => {
  it("is not configured until memory_engine_set", async () => {
    for (const [m, p] of [["memory_learn", { text: "x" }], ["memory_items_list", { limit: 5 }], ["memory_forget", { ids: ["a"] }]] as const) {
      expect((await t.rpc(m, p)).error?.message).toMatch(/not configured/);
    }
  });

  it("memory_learn writes one passage, and it is listed back under the id it answered (contract shapes)", async () => {
    await configure();
    const { id } = await ok("memory_learn", { text: "I learned x", kind: "fact", confidence: 0.7 });
    expect(letta.passages).toHaveLength(1);
    expect(letta.last).toMatchObject({ text: "I learned x", tags: ["kind:learning", "learning_kind:fact", "confidence:0.7"] });
    expect(await list({ filter: { ...learnings, observed_after: "2020-01-01T00:00:00Z" } })).toEqual({
      items: [{ id, kind: "learning", text: "I learned x", meta: { observed_at: expect.stringMatching(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{9}Z$/) } }],
      next_cursor: null,
    });
  });

  it("learns the same words twice as one item, seen the second time", async () => {
    await configure();
    const a = await ok("memory_learn", { text: "same" });
    await ok("memory_learn", { text: "between" });
    const b = await ok("memory_learn", { text: "same" });
    expect(b.id).not.toBe(a.id);
    expect((await texts()).sort()).toEqual(["between", "same"]);
  });

  it("knows the same words again whatever they hold, and never takes a near miss for them", async () => {
    await configure();
    const odd = ["100% off_sales", "C:\\new\\table", "a\nb & c?=#", "%", "\\", "ships 🚢 _ and more", "it's SAME", "it's same"];
    for (const text of [...odd, ...odd]) await ok("memory_learn", { text });
    expect((await texts()).sort()).toEqual([...odd, "%", "\\"].sort()); // nothing in those two can be searched for
  });

  it("finds the older copy however many newer learnings hold the same words", async () => {
    await configure();
    await ok("memory_learn", { text: "harbour" });
    for (let i = 0; i < 130; i++) await ok("memory_learn", { text: `harbour note ${i}` });
    await ok("memory_learn", { text: "harbour" });
    expect(letta.passages.filter((p) => p.text === "harbour")).toHaveLength(1);
    expect(letta.passages).toHaveLength(131);
  });

  it("keeps one copy when the same words are learned at the same moment, by two clients too", async () => {
    const clients = [1, 2].map(() => new LettaClient({ endpoint: letta.url }));
    letta.delayMs = 5;
    const learn = (i: number) => (clients[i % 2] as LettaClient).storeLearning({ text: "at once", learningKind: "other", confidence: 0.5 });
    await Promise.all([0, 1, 2, 3].map(learn));
    expect(letta.passages.map((p) => p.text)).toEqual(["at once"]);
    // one that fails does not hold up the next
    letta.down = true;
    const failed = learn(0);
    await expect(failed).rejects.toThrow(/503/);
    letta.down = false;
    await learn(1);
    expect(letta.passages).toHaveLength(1);
  });

  it("does not lose the copy it has when the new one cannot be written", async () => {
    await configure();
    await ok("memory_learn", { text: "precious" });
    letta.noEmbeddings = true;
    expect((await t.rpc("memory_learn", { text: "precious" })).error?.message).toMatch(/answered 500/);
    letta.noEmbeddings = false;
    expect(await texts()).toEqual(["precious"]);
  });

  it("validates memory_learn and defaults kind and confidence", async () => {
    await configure();
    expect((await t.rpc("memory_learn", { text: "" })).error?.code).toBe(-32602);
    expect((await t.rpc("memory_learn", {})).error?.code).toBe(-32602);
    await ok("memory_learn", { text: "no kind" });
    expect(letta.last?.tags).toEqual(["kind:learning", "learning_kind:other", "confidence:0.8"]);
  });

  it("lists newest first, after a time, and pages with a cursor that never skips or repeats", async () => {
    await configure();
    const client = new LettaClient({ endpoint: letta.url, apiKey: "letta-key-fake" });
    const t0 = Date.parse("2026-11-20T00:00:00Z");
    for (let i = 0; i < 7; i++) await client.storeLearning({ text: `learning ${i}`, learningKind: "other", confidence: 0.5, now: new Date(t0 + i * 86_400_000) });
    for (const limit of [1, 3, 7, 50]) {
      const seen: string[] = [];
      let cursor: string | null = null;
      let pages = 0;
      do {
        const p = await list({ limit, ...(cursor ? { cursor } : {}) });
        expect(p.items.length).toBeLessThanOrEqual(limit);
        seen.push(...p.items.map((x) => x.text));
        cursor = p.next_cursor;
        pages++;
      } while (cursor);
      expect(seen, `limit ${limit}`).toEqual([6, 5, 4, 3, 2, 1, 0].map((i) => `learning ${i}`));
      expect(pages).toBe(Math.ceil(7 / limit)); // no empty page at the end
    }
    expect((await list({ filter: { ...learnings, observed_after: "2026-11-23T12:00:00Z" } })).items.map((x) => x.text)).toEqual(["learning 6", "learning 5", "learning 4"]);
  });

  it("fills a page of more than Letta is asked for at once", async () => {
    await configure();
    const client = new LettaClient({ endpoint: letta.url, apiKey: "letta-key-fake" });
    const t0 = Date.parse("2026-11-20T00:00:00Z");
    for (let i = 0; i < 230; i++) await client.storeLearning({ text: `n${i}`, learningKind: "other", confidence: 0.5, now: new Date(t0 + i * 1000) });
    const p = await list({ limit: 210 });
    expect(new Set(p.items.map((i) => i.text)).size).toBe(210);
    expect(p.items.at(-1)?.text).toBe("n20");
    expect((await list({ limit: 210, cursor: p.next_cursor })).items).toHaveLength(20);
    for (const s of letta.seen) expect(Number(s.query.limit ?? 0)).toBeLessThanOrEqual(100);
  });

  it("keeps two learnings of one millisecond apart in time, since Letta pages wrongly between equal times", async () => {
    await configure();
    const client = new LettaClient({ endpoint: letta.url, apiKey: "letta-key-fake" });
    await client.storeLearning({ text: "a", learningKind: "other", confidence: 0.5, now: new Date("2026-11-20T00:00:00.123Z") });
    expect(letta.last?.created_at).toMatch(/^2026-11-20T00:00:00\.123\d{3}Z$/);
  });

  it("lists nothing for a kind it does not keep, and refuses a cursor it did not give", async () => {
    await configure();
    await ok("memory_learn", { text: "x" });
    expect(await list({ filter: { kinds: ["document"] } })).toEqual({ items: [], next_cursor: null });
    expect((await t.rpc("memory_items_list", { limit: 5, cursor: "garbage!", filter: learnings })).error?.message).toMatch(/cursor/);
  });

  it("memory_forget removes the ids it is given, says how many there were, and touches nothing else", async () => {
    await configure();
    await ok("memory_learn", { text: "keep" });
    const { id } = await ok("memory_learn", { text: "drop" });
    const gone = "passage-00000000-0000-4000-8000-00000000dead";
    // ids of CortexDB's day, and one that would be a path, are nothing here
    expect(await ok("memory_forget", { ids: [id, gone, id, "a".repeat(40), "../../agents", "passage-1/../x"] })).toEqual({ forgotten: 1 });
    expect(letta.deletes().map((s) => s.path.split("/").at(-1))).toEqual([id, gone]);
    expect(await texts()).toEqual(["keep"]);
  });

  it("validates memory_forget", async () => {
    await configure();
    for (const p of [{ ids: [] }, { ids: ["  "] }, { ids: [1] }, {}]) expect((await t.rpc("memory_forget", p)).error?.code).toBe(-32602);
  });

  it("answers a JSON-RPC error, with no key in it, when Letta is down or refuses", async () => {
    await configure();
    memoryHttp.fetch = (async () => {
      throw new TypeError("fetch failed");
    }) as unknown as typeof fetch;
    const r = await t.rpc("memory_learn", { text: "x" });
    expect(r.error?.message).toMatch(/Letta did not answer/);
    expect(JSON.stringify(r)).not.toContain("letta-key-fake");
    memoryHttp.fetch = (async () => new Response("denied: Bearer letta-key-fake", { status: 401 })) as unknown as typeof fetch;
    const r2 = await t.rpc("memory_items_list", { limit: 5, filter: learnings });
    expect(r2.error?.message).toMatch(/answered 401/);
    expect(r2.error?.message).not.toContain("letta-key-fake");
    // even when the key straddles the cut
    memoryHttp.fetch = (async () => new Response(`${"x".repeat(150)}letta-key-fake tail`, { status: 500 })) as unknown as typeof fetch;
    expect((await t.rpc("memory_items_list", { limit: 5, filter: learnings })).error?.message).not.toContain("letta-key");
  });

  it("does not follow a redirect with the bearer key", async () => {
    await configure();
    let redirect: string | undefined;
    memoryHttp.fetch = (async (_u: URL, init?: RequestInit) => {
      redirect = init?.redirect;
      throw new TypeError("redirect");
    }) as unknown as typeof fetch;
    await t.rpc("memory_learn", { text: "x" });
    expect(redirect).toBe("error");
  });

  it("serves the scope the operator names, stores it, and refuses one Letta would not take", async () => {
    const t2 = await startTestCore({ TEENY_MEMORY_SCOPE: "lab notes" });
    try {
      await t2.rpc("memory_engine_set", { engine: "letta", endpoint: letta.url });
      await t2.rpc("memory_learn", { text: "b" });
      expect(letta.agents.map((a) => a.name)).toEqual(["lab notes"]);
      expect(JSON.parse(readFileSync(engineFile(t2.stateDir), "utf8")).scope).toBe("lab notes");
    } finally {
      await t2.core.stop();
    }
    expect(() => new LettaClient({ endpoint: letta.url, scope: "app:tinymemory/app:learnings" })).toThrow(/scope/);
  });
});

describe("the Letta client", () => {
  const store = (c: LettaClient, text: string) => c.storeLearning({ text, learningKind: "other", confidence: 0.5 });

  it("looks the agent up once, and again after a failure or when the store was replaced under it", async () => {
    const c = new LettaClient({ endpoint: letta.url });
    letta.down = true;
    await expect(store(c, "x")).rejects.toThrow(/503/);
    letta.down = false;
    await store(c, "one");
    await store(c, "two");
    expect(letta.seen.filter((s) => s.method === "POST" && s.path === "/v1/agents/")).toHaveLength(1);
    letta.agents = [];
    letta.passages = [];
    await expect(c.recall("one")).rejects.toThrow(/404/);
    await store(c, "after");
    expect(letta.passages.map((p) => p.text)).toEqual(["after"]);
  });

  it("settles on one agent when two processes made one each on an empty store", async () => {
    const [a, b] = [new LettaClient({ endpoint: letta.url }), new LettaClient({ endpoint: letta.url })];
    await Promise.all([store(a, "from a"), store(b, "from b")]);
    expect(new Set(letta.passages.map((p) => p.agent)).size).toBe(1);
    expect(await a.recall("from")).toHaveLength(2);
  });

  it("writes times as RFC3339 with nanoseconds, however many digits Letta gave", () => {
    expect(nanos("2026-11-27T01:02:03.123456Z")).toBe("2026-11-27T01:02:03.123456000Z");
    expect(nanos("2026-11-27T01:02:03+00:00")).toBe("2026-11-27T01:02:03.000000000Z");
    expect(DEFAULT_SCOPE).toBe("teeny-learnings");
  });

  it("searches for the longest run a LIKE takes as it is, never half a character", () => {
    expect(searchable("50% of the_ships")).toBe(" of the");
    expect(searchable("\\%_")).toBe("");
    expect(searchable(`${"a".repeat(999)}🚢`)).toBe("a".repeat(999));
  });
});

describe("the contract fixtures (core/test/contract/memory_*.json)", () => {
  it("every fixture's example params are accepted and every answer matches its shape", async () => {
    const { assertMatchesContract, assertParamsMatchContract, loadContract } = await import("../contract.js");
    await configure();
    await ok("memory_learn", { text: "aaa", kind: "other", confidence: 0.8 });
    const forgetParams = { ids: [(await list()).items[0]?.id] };
    const calls: [string, Record<string, unknown>][] = [
      ["memory_learn", loadContract("memory_learn").params.example as Record<string, unknown>],
      ["memory_items_list", loadContract("memory_items_list").params.example as Record<string, unknown>],
      ["memory_forget", forgetParams],
      ["memory_engine_set", loadContract("memory_engine_set").params.example as Record<string, unknown>],
    ];
    for (const [method, params] of calls) {
      assertParamsMatchContract(method, params);
      const r = await t.rpc(method, params);
      expect(r.error, method).toBeUndefined();
      assertMatchesContract(method, r.result);
    }
    // the example the contract records for items_list holds ids as strings and observed_at with nanoseconds
    expect(loadContract("memory_items_list").response.example).toMatchObject({ items: [{ meta: { observed_at: expect.stringMatching(/\.\d{9}Z$/) } }] });
  });
});
