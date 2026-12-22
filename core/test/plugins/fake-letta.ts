// A Letta 0.16.8 stand-in over real HTTP on loopback: the routes core/src/memory/letta.ts speaks, answering
// as the real server was seen to (2026-12-22). Every request is kept so a test can say what did and did not go out.
import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import type { AddressInfo } from "node:net";

export interface Passage {
  id: string;
  agent: string;
  text: string;
  tags: string[];
  created_at: string;
}

export interface Seen {
  method: string;
  path: string;
  query: Record<string, string>;
  body?: Record<string, unknown>;
  auth: string | undefined;
}

export class FakeLettaServer {
  agents: { id: string; name: string; body: Record<string, unknown> }[] = [];
  /** In the order they were written. */
  passages: Passage[] = [];
  seen: Seen[] = [];
  /** Answer every request with 503. */
  down = false;
  /** The embedding service is down: a write or a search is a 500, the rest works. */
  noEmbeddings = false;
  /** Hold every answer back this long (ms). */
  delayMs = 0;
  /** The password every route but the health check wants, when set. */
  password: string | undefined;
  private n = 0;
  private server: Server | undefined;
  url = "";

  async start(): Promise<void> {
    this.server = createServer((req, res) => void this.handle(req, res));
    await new Promise<void>((r) => this.server?.listen(0, "127.0.0.1", r));
    this.url = `http://127.0.0.1:${(this.server.address() as AddressInfo).port}`;
  }

  async stop(): Promise<void> {
    this.server?.closeAllConnections();
    await new Promise<void>((r) => (this.server ? this.server.close(() => r()) : r()));
  }

  /** The newest passage written. */
  get last(): Passage | undefined {
    return this.passages.at(-1);
  }

  searches(): Seen[] {
    return this.seen.filter((s) => s.path.endsWith("/archival-memory/search"));
  }

  deletes(): Seen[] {
    return this.seen.filter((s) => s.method === "DELETE");
  }

  private uuid(): string {
    return `00000000-0000-4000-8000-${String(++this.n).padStart(12, "0")}`;
  }

  private async handle(req: IncomingMessage, res: ServerResponse): Promise<void> {
    const chunks: Buffer[] = [];
    for await (const c of req) chunks.push(c as Buffer);
    const url = new URL(req.url ?? "/", "http://x");
    const raw = Buffer.concat(chunks).toString("utf8");
    const body = raw ? (JSON.parse(raw) as Record<string, unknown>) : undefined;
    const q = Object.fromEntries(url.searchParams);
    const method = req.method ?? "GET";
    this.seen.push({ method, path: url.pathname, query: q, ...(body ? { body } : {}), auth: req.headers.authorization });
    if (this.delayMs) await new Promise((r) => setTimeout(r, this.delayMs));
    const json = (v: unknown, status = 200): void => {
      res.writeHead(status, { "content-type": "application/json" });
      res.end(JSON.stringify(v));
    };
    if (this.down) return json({ detail: "down" }, 503);
    if (this.password && req.headers.authorization !== `Bearer ${this.password}`) return json({ detail: "Unauthorized" }, 401);
    if (url.pathname === "/v1/agents/" && method === "GET") {
      const found = this.agents.filter((a) => !q.name || a.name === q.name);
      return json((q.order === "asc" ? found : [...found].reverse()).slice(0, Number(q.limit ?? 50)));
    }
    if (url.pathname === "/v1/agents/" && method === "POST") {
      const agent = { id: `agent-${this.uuid()}`, name: String(body?.name), body: body ?? {} };
      this.agents.push(agent);
      return json(agent);
    }
    const m = /^\/v1\/agents\/([^/]+)\/archival-memory(?:\/([^/]+))?$/.exec(url.pathname);
    if (!m) return json({ detail: "Not Found" }, 404);
    if (!this.agents.some((a) => a.id === m[1])) return json({ detail: "Agent not found" }, 404);
    const mine = this.passages.filter((p) => p.agent === m[1]);
    if (method === "DELETE") {
      if (!mine.some((p) => p.id === m[2])) return json({ detail: `Passage with id ${m[2]} not found in database.` }, 404);
      this.passages = this.passages.filter((p) => p.id !== m[2]);
      return json({ message: "deleted" });
    }
    if (method === "POST") {
      if (this.noEmbeddings) return json({ detail: "An unknown error occurred" }, 500);
      const p: Passage = { id: `passage-${this.uuid()}`, agent: String(m[1]), text: String(body?.text), tags: (body?.tags ?? []) as string[], created_at: String(body?.created_at) };
      this.passages.push(p);
      return json([p]);
    }
    if (m[2] === "search") {
      if (this.noEmbeddings) return json({ detail: "An unknown error occurred" }, 500);
      // Not a vector search: whatever shares a word, which is all a test needs.
      const words = String(q.query).toLowerCase().split(/\W+/).filter((w) => w.length > 2);
      const hits = mine.filter((p) => words.some((w) => p.text.toLowerCase().includes(w))).slice(0, Number(q.top_k ?? 10));
      return json({ results: hits.map((p) => ({ id: p.id, timestamp: p.created_at, content: p.text, tags: p.tags })), count: hits.length });
    }
    // The listing: a cursor is a passage's id, and one that is gone gives an empty page.
    const at = (p: Passage): string => p.created_at;
    let page = [...mine].sort((a, b) => (at(a) < at(b) ? -1 : 1));
    if (q.ascending === "false") page.reverse();
    if (q.search) page = page.filter((p) => like(q.search as string, p.text));
    if (q.before) {
      const ref = mine.find((p) => p.id === q.before);
      page = ref ? page.filter((p) => at(p) < at(ref)) : [];
    }
    return json(page.slice(0, Number(q.limit ?? 100)).map((p) => ({ ...p, embedding: [0.1, 0.2] })));
  }
}

/** Postgres's `lower(text) LIKE '%' || lower(search) || '%'`, with nothing in `search` escaped. */
function like(search: string, text: string): boolean {
  let re = "";
  for (let i = 0; i < search.length; i++) {
    const c = search[i] as string;
    if (c === "%") re += "[^]*";
    else if (c === "_") re += "[^]";
    else re += (c === "\\" ? (search[++i] ?? "") : c).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }
  return new RegExp(re, "i").test(text);
}
