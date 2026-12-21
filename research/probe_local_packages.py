"""Runs the most installed MCP packages in an isolated environment and retrieves their tools.
For each package: fresh temporary directory (HOME and working folder), emptied environment
(only PATH, proxy and certificates kept; no real token), dummy values for keys a server
requires at startup, then initialize + tools/list over stdio. No tool is called.
The process and its children are killed after the response or at timeout.
Usage: python3 -I research/probe_local_packages.py <out.json> [workdir]
"""
import json, os, shutil, signal, subprocess, sys, tempfile, threading, time, queue
import concurrent.futures as cf

TIMEOUT = 150  # download included
KEEP_ENV = ["PATH", "HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "NO_PROXY", "no_proxy",
            "NODE_EXTRA_CA_CERTS", "NODE_OPTIONS", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "npm_config_https_proxy",
            "npm_config_noproxy", "GLOBAL_AGENT_HTTPS_PROXY", "GLOBAL_AGENT_NO_PROXY", "UV_NATIVE_TLS"]
DUMMY = "dummy-not-a-real-key"
DUMMY_ENV = {k: DUMMY for k in [
    "GITHUB_PERSONAL_ACCESS_TOKEN", "GITHUB_TOKEN", "BRAVE_API_KEY", "FIRECRAWL_API_KEY", "TAVILY_API_KEY",
    "NOTION_TOKEN", "OPENAPI_MCP_HEADERS", "FIGMA_API_KEY", "SLACK_BOT_TOKEN", "STRIPE_SECRET_KEY",
    "SENTRY_ACCESS_TOKEN", "SUPABASE_ACCESS_TOKEN", "MAGIC_API_KEY", "API_KEY", "ANTHROPIC_API_KEY",
    "AZURE_DEVOPS_ORG", "MDB_MCP_CONNECTION_STRING"]}
DUMMY_ENV.update({"SLACK_TEAM_ID": "T00000000", "OPENAPI_MCP_HEADERS": '{"Authorization":"Bearer dummy"}'})

# Documented invocation of each package (subcommands and required arguments). {tmp} = empty folder.
PKGS = {
    "npm:@playwright/mcp": [],
    "npm:@upstash/context7-mcp": [],
    "npm:@modelcontextprotocol/server-filesystem": ["{tmp}"],
    "npm:@modelcontextprotocol/server-sequential-thinking": [],
    "npm:@modelcontextprotocol/server-github": [],
    "npm:@modelcontextprotocol/server-memory": [],
    "npm:chrome-devtools-mcp": [],
    "npm:shadcn": ["mcp"],
    "npm:@modelcontextprotocol/server-postgres": ["postgresql://localhost:1/none"],
    "npm:@supabase/mcp-server-supabase": ["--read-only"],
    "npm:@modelcontextprotocol/server-puppeteer": [],
    "npm:next-devtools-mcp": [],
    "pypi:mcp-server-fetch": [],
    "npm:@modelcontextprotocol/server-brave-search": [],
    "pypi:mcp-server-git": ["--repository", "{tmp}"],
    "npm:@modelcontextprotocol/server-fetch": [],
    "npm:firecrawl-mcp": [],
    "npm:task-master-ai": [],
    "npm:@azure/mcp": ["server", "start"],
    "npm:@executeautomation/playwright-mcp-server": [],
    "npm:@modelcontextprotocol/server-git": [],
    "npm:@azure-devops/mcp": ["dummyorg"],
    "npm:tavily-mcp": [],
    "npm:@notionhq/notion-mcp-server": [],
    "npm:@modelcontextprotocol/server-sqlite": ["{tmp}/db.sqlite"],
    "npm:figma-developer-mcp": ["--stdio"],
    "pypi:awslabs.aws-documentation-mcp-server": [],
    "pypi:mcp-server-time": [],
    "pypi:markitdown-mcp": [],
    "npm:@modelcontextprotocol/server-slack": [],
    "npm:@angular/cli": ["mcp"],
    "npm:firebase-tools": ["mcp"],
    "npm:@21st-dev/magic": [],
    "npm:@stripe/mcp": ["--tools=all", "--api-key=" + DUMMY],
    "pypi:mcp-server-sqlite": ["--db-path", "{tmp}/db.sqlite"],
    "npm:@sentry/mcp-server": ["--access-token=" + DUMMY],
    "npm:mongodb-mcp-server": ["--readOnly"],
    "npm:@magicuidesign/mcp": [],
    "pypi:serena-agent": ["start-mcp-server", "--project", "{tmp}"],
}


def run(ident, extra, base):
    kind, pkg = ident.split(":", 1)
    tmp = tempfile.mkdtemp(prefix="pkg-", dir=base)
    args = [a.replace("{tmp}", tmp) for a in extra]
    cmd = (["npx", "-y", pkg] if kind == "npm" else ["uvx", pkg]) + args
    env = {k: os.environ[k] for k in KEEP_ENV if k in os.environ}
    env.update(DUMMY_ENV)
    env.update({"HOME": tmp, "TMPDIR": tmp, "npm_config_cache": os.path.join(base, "npm-cache"),
                "UV_CACHE_DIR": os.path.join(base, "uv-cache"), "CI": "1", "NO_COLOR": "1"})
    t0 = time.time()
    try:
        p = subprocess.Popen(cmd, cwd=tmp, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, start_new_session=True, text=True, bufsize=1)
    except Exception as e:
        return {"ident": ident, "status": "spawn_error", "detail": str(e)[:200]}
    q = queue.Queue()
    threading.Thread(target=lambda: [q.put(l) for l in p.stdout], daemon=True).start()
    err = []
    threading.Thread(target=lambda: [err.append(l) for l in p.stderr], daemon=True).start()

    def send(m):
        p.stdin.write(json.dumps(m) + "\n"); p.stdin.flush()

    def wait_id(i):
        while time.time() - t0 < TIMEOUT:
            try:
                l = q.get(timeout=1)
            except queue.Empty:
                if p.poll() is not None and q.empty():
                    return None
                continue
            try:
                m = json.loads(l)
            except Exception:
                continue
            if m.get("id") == i:
                return m
        return None

    out = {"ident": ident, "cmd": " ".join(c if DUMMY not in c else "<dummy>" for c in cmd[:3] + args)}
    try:
        send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "factcard-research", "version": "0.1"}}})
        init = wait_id(1)
        if not init or "result" not in init:
            out.update(status="init_failed", stderr="".join(err)[-400:])
        else:
            send({"jsonrpc": "2.0", "method": "notifications/initialized"})
            send({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
            tl = wait_id(2)
            if not tl or "result" not in tl:
                out.update(status="list_failed", stderr="".join(err)[-400:], detail=str(tl)[:300])
            else:
                out.update(status="ok", serverInfo=init["result"].get("serverInfo"),
                           instructions=init["result"].get("instructions"), tools=tl["result"].get("tools", []))
    except Exception as e:
        out.update(status="error", detail=str(e)[:200], stderr="".join(err)[-400:])
    finally:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except Exception:
            pass
        shutil.rmtree(tmp, ignore_errors=True)
    out["secs"] = round(time.time() - t0, 1)
    return out


def main():
    base = sys.argv[2] if len(sys.argv) > 2 else tempfile.mkdtemp(prefix="factcard-probe-")
    os.makedirs(base, exist_ok=True)
    with cf.ThreadPoolExecutor(4) as ex:
        res = list(ex.map(lambda kv: run(kv[0], kv[1], base), PKGS.items()))
    for r in res:
        print(f"{r['status']:12} {len(r.get('tools') or []):4} tools  {r['secs']:6}s  {r['ident']}", file=sys.stderr)
    json.dump({"probed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "results": res},
              open(sys.argv[1], "w"), ensure_ascii=False)


if __name__ == "__main__":
    main()
