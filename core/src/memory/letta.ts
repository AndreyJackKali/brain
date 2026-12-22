// A client for a self-hosted Letta server's REST API (letta/letta 0.16.8, the
// MemGPT server), where Teeny's learnings are kept. One Letta agent holds them:
// a learning is one passage of its archival memory. The agent is never sent a
// message, so no model runs in Letta; it only embeds what is written and
// searched, and Teeny's own agents do the thinking.
//
// This module is plain Node (fetch): the teeny-letta plugin imports it too
// (recall, capture and the memory tools), so it must not import anything of the core.

/** The Letta agent that holds the learnings, by name, unless TEENY_MEMORY_SCOPE names another. */
export const DEFAULT_SCOPE = "teeny-learnings";

/**
 * How Letta embeds passages. It is written on the agent when the agent is made and every passage
 * after that uses it: changing it here changes nothing for a store that exists, and vectors of two
 * models cannot be compared, so a new model means a new store. The key is the server's (OPENAI_API_KEY
 * in secrets/letta.env).
 */
const EMBEDDING = {
  embedding_endpoint_type: "openai",
  embedding_endpoint: "https://api.surplusintelligence.ai/v1",
  embedding_model: "venice-embed-1",
  embedding_dim: 3072,
  embedding_chunk_size: 300,
};
/** Letta wants a model on every agent. This one is never called, and the address answers nobody. */
const NO_MODEL = { model: "none", model_endpoint_type: "openai", model_endpoint: "http://127.0.0.1:9/v1", context_window: 8192 };

export class LettaError extends Error {
  constructor(
    message: string,
    public readonly status?: number,
  ) {
    super(message);
    this.name = "LettaError";
  }
}

/** Hosts where plain http never leaves the machine. */
function isLoopbackHost(host: string): boolean {
  const h = host.replace(/^\[|\]$/g, "").toLowerCase();
  return h === "localhost" || h === "::1" || /^127(\.\d{1,3}){3}$/.test(h);
}

/** Throws unless the endpoint is https, or http on this machine (where the compose Letta listens). */
export function assertSafeEndpoint(endpoint: string): void {
  let url: URL;
  try {
    url = new URL(endpoint);
  } catch {
    throw new LettaError("the Letta endpoint must be an http(s) URL");
  }
  if (url.protocol === "https:") return;
  if (url.protocol === "http:" && isLoopbackHost(url.hostname)) return;
  throw new LettaError("the Letta endpoint must be https (plain http is only allowed on this machine)");
}

/** True when two endpoint strings name the same URL. */
export function sameEndpoint(a: string, b: string): boolean {
  try {
    return new URL(a).href === new URL(b).href;
  } catch {
    return false;
  }
}

export interface LettaOptions {
  endpoint: string;
  apiKey?: string;
  scope?: string;
  timeoutMs?: number;
  fetch?: typeof fetch;
}

export interface Learning {
  id: string;
  kind: "learning";
  text: string;
  meta: { observed_at: string };
}

export interface ListPage {
  items: Learning[];
  next_cursor: string | null;
}

interface Passage {
  id: string;
  text: string;
  created_at: string;
}

/** Any time Letta writes, as RFC3339 in UTC with nanoseconds, which is what the Python readers saw. */
export function nanos(at: string): string {
  const m = /^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d{1,9}))?(?:Z|\+00:00)$/.exec(at);
  return m ? `${m[1]}.${(m[2] ?? "").padEnd(9, "0")}Z` : at;
}

/**
 * The part of a text Letta's search can be given. Its search is a SQL LIKE that escapes nothing, so
 * `\`, `%` and `_` in a text do not mean themselves there: the longest run without them does, and it
 * finds every passage that holds the whole text (and maybe more: the caller compares).
 */
export function searchable(text: string): string {
  const longest = text.split(/[\\%_]/).reduce((a, b) => (b.length > a.length ? b : a), "");
  // Not a code point cut in half: that would not encode.
  return longest.slice(0, 1000).replace(/[\uD800-\uDBFF]$/, "");
}

/** A page of the listing. Every passage comes with its 4096 floats (65 KB), so not more. */
const PAGE = 100;
/** A write embeds first, and the embedding service can take seconds when it is busy. */
const WRITE_TIMEOUT_MS = 30_000;
/** The characters Letta takes in an agent's name. */
const AGENT_NAME = /^[\p{L}\p{N} _'-]+$/u;

/** The last write this process began, whichever client began it. */
let writes: Promise<unknown> = Promise.resolve();

export class LettaClient {
  private readonly endpoint: string;
  private readonly scope: string;
  private readonly timeoutMs: number;
  private readonly doFetch: typeof fetch;
  private agent: Promise<string> | undefined;

  constructor(private readonly opts: LettaOptions) {
    assertSafeEndpoint(opts.endpoint);
    this.endpoint = opts.endpoint.endsWith("/") ? opts.endpoint : `${opts.endpoint}/`;
    this.scope = opts.scope ?? DEFAULT_SCOPE;
    if (!AGENT_NAME.test(this.scope)) throw new LettaError("the memory scope names a Letta agent: letters, digits, spaces, - _ and ' only");
    this.timeoutMs = opts.timeoutMs ?? 10_000;
    this.doFetch = opts.fetch ?? fetch;
  }

  private async call(method: "GET" | "POST" | "DELETE", route: string, opts: { body?: unknown; query?: Record<string, string>; timeoutMs?: number } = {}): Promise<unknown> {
    const url = new URL(route, this.endpoint);
    for (const [k, v] of Object.entries(opts.query ?? {})) url.searchParams.set(k, v);
    const headers: Record<string, string> = { accept: "application/json" };
    if (opts.body !== undefined) headers["content-type"] = "application/json";
    if (this.opts.apiKey) headers.authorization = `Bearer ${this.opts.apiKey}`;
    let res: Response;
    let text: string;
    try {
      res = await this.doFetch(url, {
        method,
        headers,
        ...(opts.body !== undefined ? { body: JSON.stringify(opts.body) } : {}),
        signal: AbortSignal.timeout(opts.timeoutMs ?? this.timeoutMs),
        // The bearer key and the query go to the configured service only, never to a redirect target.
        redirect: "error",
      });
      text = await res.text();
    } catch (e) {
      throw new LettaError(`Letta did not answer: ${(e as Error).name}`);
    }
    if (!res.ok) {
      // The body can echo a request: keep a short excerpt only, never the key.
      // Redact before cutting, so a key that straddles the cut is not left half-visible.
      const whole = this.opts.apiKey ? text.split(this.opts.apiKey).join("[redacted]") : text;
      const safe = whole.slice(0, 160).replace(/\s+/g, " ");
      throw new LettaError(`Letta answered ${res.status} for ${method} ${route}: ${safe}`, res.status);
    }
    try {
      return JSON.parse(text) as unknown;
    } catch {
      throw new LettaError(`Letta answered ${route} with something that is not JSON`);
    }
  }

  private async findAgent(): Promise<string | undefined> {
    // The oldest of that name: two processes that both made one on an empty store settle on the same.
    const found = await this.call("GET", "v1/agents/", { query: { name: this.scope, order: "asc", limit: "1" } });
    const id = Array.isArray(found) ? (found[0] as { id?: unknown } | undefined)?.id : undefined;
    return typeof id === "string" ? id : undefined;
  }

  private async makeAgent(): Promise<string> {
    const found = await this.findAgent();
    if (found) return found;
    await this.call("POST", "v1/agents/", {
      body: {
        name: this.scope,
        description: "Holds Teeny's learnings in its archival memory. Never sent a message.",
        agent_type: "memgpt_v2_agent",
        llm_config: NO_MODEL,
        embedding_config: EMBEDDING,
        include_base_tools: false,
        memory_blocks: [],
      },
    });
    const made = await this.findAgent();
    if (!made) throw new LettaError("Letta made the memory agent but does not list it");
    return made;
  }

  /** One call on the memory agent's archival memory. The agent is looked up, or made, once. */
  private async archival(method: "GET" | "POST" | "DELETE", route: string, opts: Parameters<LettaClient["call"]>[2] = {}): Promise<unknown> {
    this.agent ??= this.makeAgent();
    const agent = this.agent;
    let id: string;
    try {
      id = await agent;
    } catch (e) {
      if (this.agent === agent) this.agent = undefined; // asked again on the next call
      throw e;
    }
    try {
      return await this.call(method, `v1/agents/${encodeURIComponent(id)}/archival-memory${route}`, opts);
    } catch (e) {
      // Gone with its store, perhaps: the next call looks again. (A DELETE's 404 is the passage's.)
      if (method !== "DELETE" && e instanceof LettaError && e.status === 404 && this.agent === agent) this.agent = undefined;
      throw e;
    }
  }

  /** True when Letta answers, takes the key, and has the memory agent (made here on an empty store). */
  async ready(): Promise<boolean> {
    try {
      await this.archival("GET", "", { query: { limit: "1" } });
      return true;
    } catch {
      return false;
    }
  }

  private async passages(query: Record<string, string>): Promise<Passage[]> {
    const got = await this.archival("GET", "", { query: { ascending: "false", ...query } });
    if (!Array.isArray(got)) throw new LettaError("Letta's listing is not a list");
    return (got as Partial<Passage>[]).filter((p): p is Passage => typeof p?.id === "string" && typeof p.text === "string" && typeof p.created_at === "string");
  }

  /** Keeps one learning. The same words again are the same learning, seen now: the older copy goes. */
  storeLearning(input: { text: string; learningKind: string; confidence: number; now?: Date }): Promise<{ id: string }> {
    // One at a time: of two at once, neither would find the other's copy.
    const done = writes.then(() => this.write(input));
    writes = done.catch(() => undefined);
    return done;
  }

  private async write(input: { text: string; learningKind: string; confidence: number; now?: Date }): Promise<{ id: string }> {
    const search = searchable(input.text);
    const older: string[] = [];
    let cursor: string | undefined;
    if (search.trim()) {
      do {
        const page = await this.listLearnings({ limit: PAGE - 1, search, ...(cursor ? { cursor } : {}) });
        older.push(...page.items.filter((i) => i.text === input.text).map((i) => i.id));
        cursor = page.next_cursor ?? undefined;
      } while (cursor);
    }
    // Letta orders by time and pages wrongly between equal times: random microseconds keep them apart.
    const micros = String(Math.floor(Math.random() * 1000)).padStart(3, "0");
    const created = (await this.archival("POST", "", {
      body: {
        text: input.text,
        tags: ["kind:learning", `learning_kind:${input.learningKind}`, `confidence:${input.confidence}`],
        created_at: (input.now ?? new Date()).toISOString().replace("Z", `${micros}Z`),
      },
      timeoutMs: WRITE_TIMEOUT_MS,
    })) as { id?: unknown }[];
    const id = Array.isArray(created) ? created[0]?.id : undefined;
    if (typeof id !== "string") throw new LettaError("Letta took the learning but named no passage");
    await this.forget(older);
    return { id };
  }

  /**
   * Learnings, newest first, written after `observedAfter` when given; with `search`, only those whose
   * text holds it (any case). The cursor is the last passage given, so list to the end before forgetting:
   * Letta answers a cursor whose passage is gone with an empty page.
   */
  async listLearnings(opts: { limit: number; cursor?: string; observedAfter?: string; search?: string }): Promise<ListPage> {
    if (opts.cursor !== undefined && !/^passage-[0-9a-f-]+$/.test(opts.cursor)) throw new LettaError("the cursor is not one this listing gave");
    const after = opts.observedAfter ? Date.parse(opts.observedAfter) : NaN;
    const items: Learning[] = [];
    let before = opts.cursor;
    for (;;) {
      // One more than wanted says whether there is a next page.
      const size = Math.min(PAGE, opts.limit + 1 - items.length);
      const page = await this.passages({ limit: String(size), ...(before ? { before } : {}), ...(opts.search ? { search: opts.search } : {}) });
      for (const p of page) {
        if (Date.parse(p.created_at) <= after) return { items, next_cursor: null };
        if (items.length === opts.limit) return { items, next_cursor: before ?? null };
        items.push({ id: p.id, kind: "learning", text: p.text, meta: { observed_at: nanos(p.created_at) } });
        before = p.id;
      }
      if (page.length < size) return { items, next_cursor: null };
    }
  }

  /** Forgets learnings by id, for good; returns how many there were to forget. */
  async forget(ids: string[]): Promise<number> {
    let forgotten = 0;
    for (const id of new Set(ids.map((s) => s.trim()).filter(Boolean))) {
      // Not an id of Letta's (it would be refused, or be a path of its own): nothing is stored under it.
      if (!/^passage-[0-9a-f-]+$/.test(id)) continue;
      try {
        await this.archival("DELETE", `/${id}`);
        forgotten++;
      } catch (e) {
        if (!(e instanceof LettaError && e.status === 404)) throw e;
      }
    }
    return forgotten;
  }

  /** The texts nearest in meaning to the query, best first, at most `limit`. */
  async recall(query: string, limit = 30): Promise<string[]> {
    const got = (await this.archival("GET", "/search", { query: { query, top_k: String(limit) } })) as { results?: { content?: unknown }[] };
    if (!Array.isArray(got?.results)) throw new LettaError("Letta's search answered without results");
    return got.results.map((r) => (typeof r.content === "string" ? r.content.trim() : "")).filter(Boolean);
  }
}
