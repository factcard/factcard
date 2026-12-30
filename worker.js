// Factcard observatory: static site plus a small read-only MCP server (factcard.dev/mcp).
//
// Everything is served from the static files of this repository (env.ASSETS); the worker
// only answers the paths listed in wrangler.jsonc "run_worker_first":
//   POST /mcp                         MCP, Streamable HTTP, stateless, JSON responses (no SSE)
//   GET  /mcp/server-card             MCP Server Card (SEP-2127)
//   GET  /.well-known/mcp-registry-auth  public key proving the factcard.dev namespace to the
//                                     official MCP registry
// No state and no calls to other hosts. Usage is counted (see `count`): the kind of call, the tool
// name and the name of the client software. No IP address, no arguments, no answer, no identifier.

const VERSION = "0.1.0";
const NAME = "dev.factcard/observatory";
const MCP_URL = "https://factcard.dev/mcp";
const PROTOCOLS = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"];
// "v=MCPv1; k=ed25519; p=<base64 public key>", from `mcp-publisher` setup (public, not a secret).
const REGISTRY_AUTH = "v=MCPv1; k=ed25519; p=vkWC2faFG/5KVcOPyUK790RL2GGFatQ96P0d0FVS+3c=";

const DESCRIPTION = "Daily, read-only measurements of the text AI models read from MCP servers and A2A agent cards.";

const INSTRUCTIONS =
  "Factcard is an independent, non-commercial observatory. It publishes daily counts about the text that " +
  "AI models read before they act: the official MCP registry, a fixed panel of 1,000 open MCP servers and " +
  "fixed panels of public A2A Agent Cards. It publishes counts and measurement notes only: no third-party " +
  "text, no ranking of publishers. Each figure has a measurement note with its method, sample, error rates " +
  "and limits; quote the note's limits along with the figure. Data: CC BY 4.0, cite \"The Factcard authors, " +
  "Factcard observatory, https://factcard.dev\".";

const RO = { readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false };

const TOOLS = [
  {
    name: "get_latest_indicators",
    title: "Daily indicators",
    description:
      "Returns the observatory's indicators for one day (default: the latest pass): MCP registry size and " +
      "churn, availability and changes of tool definitions in the panel of 1,000 open MCP servers, and A2A Agent Card " +
      "availability, declared versions, signatures and text changes. Counts only.",
    inputSchema: {
      type: "object",
      properties: { day: { type: "string", pattern: "^\\d{4}-\\d{2}-\\d{2}$", description: "Day of the pass, YYYY-MM-DD. Omit for the latest." } },
      additionalProperties: false,
    },
    annotations: RO,
  },
  {
    name: "get_indicator_history",
    title: "Indicator history",
    description:
      "Returns one row per archived day with the main indicators (registry size, panel servers answering out of " +
      "those contacted, substantive changes of tool definitions and, among them, of the text the model reads, median text volume, A2A cards served, signed cards and valid signatures).",
    inputSchema: {
      type: "object",
      properties: { days: { type: "integer", minimum: 1, maximum: 366, description: "Number of most recent days. Default 14." } },
      additionalProperties: false,
    },
    annotations: RO,
  },
  {
    name: "get_recent_changes",
    title: "Recent changes",
    description:
      "Returns the latest entries of the observatory's change feed: what changed at each daily pass, " +
      "notable changes first. Counts only; no server or publisher is named.",
    inputSchema: {
      type: "object",
      properties: { limit: { type: "integer", minimum: 1, maximum: 30, description: "Number of entries. Default 7." } },
      additionalProperties: false,
    },
    annotations: RO,
  },
  {
    name: "list_measurement_notes",
    title: "Measurement notes",
    description: "Lists the measurement notes (one per study: question, method, sample, results, error rates, limits) with their identifiers.",
    inputSchema: { type: "object", properties: {}, additionalProperties: false },
    annotations: RO,
  },
  {
    name: "get_measurement_note",
    title: "Read a measurement note",
    description: "Returns the full text (Markdown) of one measurement note, by the identifier given by list_measurement_notes.",
    inputSchema: {
      type: "object",
      properties: { id: { type: "string", pattern: "^[a-z0-9-]{1,80}$", description: "Note identifier, e.g. 2026-12-framing-in-the-field." } },
      required: ["id"],
      additionalProperties: false,
    },
    annotations: RO,
  },
];

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, Accept, Mcp-Protocol-Version, Mcp-Session-Id, If-None-Match",
  "Access-Control-Expose-Headers": "ETag, Mcp-Protocol-Version",
};

function serverCard() {
  return {
    $schema: "https://static.modelcontextprotocol.io/schemas/v1/server-card.schema.json",
    name: NAME,
    title: "Factcard observatory",
    version: VERSION,
    description: DESCRIPTION,
    websiteUrl: "https://factcard.dev",
    repository: { url: "https://github.com/factcard/factcard", source: "github" },
    remotes: [{ type: "streamable-http", url: MCP_URL, supportedProtocolVersions: PROTOCOLS }],
  };
}

class ToolError extends Error {}

async function asset(env, request, path) {
  const r = await env.ASSETS.fetch(new Request(new URL(path, request.url)));
  if (!r.ok) throw new ToolError(`not available: ${path}`);
  return r.text();
}

async function summaryRows(env, request) {
  const t = await asset(env, request, "/observatory/archive/summary.jsonl");
  return t.split("\n").filter((l) => l.trim()).map((l) => JSON.parse(l));
}

// Hosts actually contacted. Excluded hosts (opt-out, or three 403 in a row) are never counted as down.
function contacted(p) {
  return p.panel_size == null ? null : p.panel_size - (p.opted_out ?? 0);
}

function historyRow(r) {
  const p = r.panel || {}, g = r.registry || {}, a = r.a2a || {};
  const gh = (a.lists || {})["github-2026-12"] || {};
  return {
    day: r.day,
    mcp_registry_servers: g.servers_after ?? null,
    mcp_panel_answered: p.ok ?? null,
    mcp_panel_contacted: contacted(p),
    mcp_panel_substantive_changes: p.content_changed_substantive ?? null,
    mcp_panel_text_changes: p.text_changed ?? null,
    mcp_median_text_chars: p.text_volume_median ?? null,
    mcp_selection_framing: (p.framing || {}).any ?? null,
    a2a_seccard_cards_served: a.ok ?? null,
    a2a_seccard_hosts_contacted: contacted(a),
    a2a_github_cards_served: gh.ok ?? null,
    a2a_github_hosts_contacted: contacted(gh),
    a2a_signed: a.ok == null ? null : (a.signed ?? 0) + (gh.signed ?? 0),
    a2a_signatures_valid: a.signature_check === "ok" ? (a.signed_valid ?? 0) + (gh.signed_valid ?? 0) : null,
  };
}

async function callTool(env, request, name, args) {
  args = args || {};
  if (name === "get_latest_indicators") {
    const rows = await summaryRows(env, request);
    const row = args.day ? rows.find((r) => r.day === args.day) : rows[rows.length - 1];
    if (!row) throw new ToolError(`no pass archived for ${args.day}; first day ${rows[0].day}, last ${rows[rows.length - 1].day}`);
    return { ...row, source: "https://factcard.dev/observatory/archive/summary.jsonl", licence: "CC BY 4.0" };
  }
  if (name === "get_indicator_history") {
    const n = Math.min(Math.max(parseInt(args.days ?? 14, 10) || 14, 1), 366);
    const rows = await summaryRows(env, request);
    return { rows: rows.slice(-n).map(historyRow), first_day_archived: rows[0].day, licence: "CC BY 4.0" };
  }
  if (name === "get_recent_changes") {
    const n = Math.min(Math.max(parseInt(args.limit ?? 7, 10) || 7, 1), 30);
    const feed = JSON.parse(await asset(env, request, "/feed.json"));
    return { entries: feed.items.slice(0, n).map((i) => ({ title: i.title, date: i.date_published, text: i.content_text })) };
  }
  const index = JSON.parse(await asset(env, request, "/docs/data/index.json"));
  if (name === "list_measurement_notes") return { notes: index.notes };
  if (name === "get_measurement_note") {
    const note = index.notes.find((x) => x.id === args.id);
    if (!note) throw new ToolError(`unknown note id: ${args.id}; call list_measurement_notes`);
    return { id: note.id, title: note.title, url: note.url, markdown: await asset(env, request, note.path) };
  }
  throw new ToolError(`unknown tool: ${name}`);
}

async function handleRpc(env, request, msg) {
  const id = (msg || {}).id;
  const ok = (result) => ({ jsonrpc: "2.0", id, result });
  const err = (code, message) => ({ jsonrpc: "2.0", id: id ?? null, error: { code, message } });
  if (!msg || msg.jsonrpc !== "2.0" || typeof msg.method !== "string") return err(-32600, "invalid request");
  if (id === undefined) return null; // notification: nothing to answer
  switch (msg.method) {
    case "initialize": {
      const asked = (msg.params || {}).protocolVersion;
      return ok({
        protocolVersion: PROTOCOLS.includes(asked) ? asked : PROTOCOLS[0],
        capabilities: { tools: { listChanged: false } },
        serverInfo: { name: "factcard-observatory", title: "Factcard observatory", version: VERSION, websiteUrl: "https://factcard.dev" },
        instructions: INSTRUCTIONS,
      });
    }
    case "ping":
      return ok({});
    case "tools/list":
      return ok({ tools: TOOLS });
    case "tools/call": {
      const p = msg.params || {};
      if (!TOOLS.some((t) => t.name === p.name)) return err(-32602, `unknown tool: ${p.name}`);
      try {
        const data = await callTool(env, request, p.name, p.arguments);
        return ok({ content: [{ type: "text", text: JSON.stringify(data, null, 1) }], structuredContent: data, isError: false });
      } catch (e) {
        if (!(e instanceof ToolError)) throw e;
        return ok({ content: [{ type: "text", text: e.message }], isError: true });
      }
    }
    default:
      return err(-32601, `method not found: ${msg.method}`);
  }
}

// First word of a software name ("claude-ai", "python-httpx"), without version or comment.
function software(s) {
  const m = /^[A-Za-z][A-Za-z0-9._-]{0,39}/.exec(typeof s === "string" ? s.trim() : "");
  return m ? m[0].toLowerCase() : "unknown";
}

// One anonymous line per useful call. Columns: blob1 method, blob2 tool, blob3 client name (declared at
// initialize, else the first word of User-Agent), blob4 "self" for the observatory's own checks, which
// send the header "X-Factcard-Check". Counting must never break an answer.
function count(env, request, msg) {
  try {
    if (!env.USAGE || !msg || !["initialize", "tools/list", "tools/call"].includes(msg.method)) return;
    const p = msg.params || {};
    const tool = msg.method !== "tools/call" ? "" : TOOLS.some((t) => t.name === p.name) ? p.name : "unknown";
    const client = software((p.clientInfo || {}).name || request.headers.get("User-Agent"));
    const who = request.headers.has("X-Factcard-Check") ? "self" : "other";
    env.USAGE.writeDataPoint({ blobs: [msg.method, tool, client, who], doubles: [1], indexes: [msg.method] });
  } catch { /* not counted */ }
}

function json(body, status = 200, extra = {}) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", ...CORS, ...extra } });
}

async function mcp(request, env) {
  if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });
  if (request.method !== "POST") return new Response("Method Not Allowed: this server answers POST only (no SSE stream).", { status: 405, headers: { Allow: "POST, OPTIONS", ...CORS } });
  let body;
  try {
    body = await request.json();
  } catch {
    return json({ jsonrpc: "2.0", id: null, error: { code: -32700, message: "parse error" } }, 400);
  }
  for (const m of Array.isArray(body) ? body.slice(0, 20) : [body]) count(env, request, m);
  if (Array.isArray(body)) {
    const out = (await Promise.all(body.map((m) => handleRpc(env, request, m)))).filter(Boolean);
    return out.length ? json(out) : new Response(null, { status: 202, headers: CORS });
  }
  const out = await handleRpc(env, request, body);
  return out ? json(out) : new Response(null, { status: 202, headers: CORS });
}

async function card(request) {
  if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });
  const body = JSON.stringify(serverCard(), null, 2);
  const etag = '"' + VERSION + "-" + body.length + '"';
  const headers = { "Content-Type": "application/mcp-server-card+json", "Cache-Control": "public, max-age=3600", ETag: etag, ...CORS };
  if (request.headers.get("If-None-Match") === etag) return new Response(null, { status: 304, headers });
  return new Response(body, { headers });
}

export default {
  async fetch(request, env) {
    const path = new URL(request.url).pathname.replace(/\/+$/, "");
    if (path === "/mcp") return mcp(request, env);
    if (path === "/mcp/server-card") return card(request);
    if (path === "/.well-known/mcp-registry-auth")
      return REGISTRY_AUTH ? new Response(REGISTRY_AUTH + "\n", { headers: { "Content-Type": "text/plain" } }) : new Response("Not found", { status: 404 });
    return env.ASSETS.fetch(request);
  },
};
