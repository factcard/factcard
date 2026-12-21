#!/usr/bin/env python3
"""Collects MCP configurations published in public GitHub repositories (real inventories).
Run ON YOUR OWN MACHINE, with the GitHub CLI (`gh`) logged in to your account:
    gh auth status
    python3 research/collect_mcp_configs.py --out mcp-configs.jsonl
What the script does:
  1. searches, through the code search API, for the MCP configuration files of common clients;
  2. downloads each file found (read-only, public repositories);
  3. extracts ONLY the identity of the servers (package name, image, URL host + path);
  4. writes one JSON line per file to --out.
What it NEVER writes: the repository name or the path (replaced by a digest), environment
variables, headers, arguments other than the package identifier, URL parameters.
These files often contain API keys: they do not leave your machine.
GitHub limits: code search is rate-limited (≈ 10 requests / minute) and returns only
1,000 results per query; the script splits by file size and waits between requests.
Expect about 1 to 2 hours for a full collection. Safe to interrupt: re-running the same
command resumes where it stopped (files already processed are skipped).
Useful options:
    --max-files 200      for a quick trial
    --queries cursor     for a single family of files (see QUERIES)
"""
import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse

# File families: (name, query, expected key). Code search requires a content term.
QUERIES = {
    "claude_desktop": ("filename:claude_desktop_config.json mcpServers", "mcpServers"),
    "claude_code": ("filename:.mcp.json mcpServers", "mcpServers"),
    "cursor": ("path:.cursor filename:mcp.json mcpServers", "mcpServers"),
    "vscode": ("path:.vscode filename:mcp.json servers", "servers"),
    "windsurf": ("filename:mcp_config.json mcpServers", "mcpServers"),
    "cline": ("filename:cline_mcp_settings.json mcpServers", "mcpServers"),
    "roo": ("path:.roo filename:mcp.json mcpServers", "mcpServers"),
}
SIZE_SLICES = ["<200", "200..400", "400..700", "700..1000", "1000..1500", "1500..2500", "2500..5000", ">5000"]
SEARCH_PAUSE = 7.0  # seconds between two search requests
EXAMPLE_HINT = re.compile(r"(^|/)(examples?|samples?|docs?|templates?|fixtures?|tests?|demo)(/|$)", re.I)


# ---------------------------------------------------------------------------------------------
# GitHub access via gh (the script handles no token)

def gh_json(args, tries=4):
    for a in range(tries):
        p = subprocess.run(["gh", "api", *args], capture_output=True, text=True)
        if p.returncode == 0:
            return json.loads(p.stdout or "null")
        err = (p.stderr or "") + (p.stdout or "")
        if "rate limit" in err.lower() or "secondary" in err.lower() or "403" in err or "429" in err:
            wait = 60 * (a + 1)
            print(f"  limite GitHub, pause {wait} s", file=sys.stderr)
            time.sleep(wait)
            continue
        if "404" in err or "Not Found" in err:
            return None
        time.sleep(3 * (a + 1))
    return None


def search(query, page):
    return gh_json(["-X", "GET", "search/code", "-f", f"q={query}", "-f", "per_page=100", "-f", f"page={page}"])


def fetch_file(repo, path, ref):
    q = urllib.parse.quote(path)
    d = gh_json([f"repos/{repo}/contents/{q}?ref={ref}"])
    if not d or d.get("encoding") != "base64":
        return None
    try:
        return base64.b64decode(d["content"]).decode("utf-8", "replace")
    except Exception:
        return None


# ---------------------------------------------------------------------------------------------
# Lenient parsing (JSONC: comments and trailing commas, common in VS Code files)

def parse_jsonc(text):
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1]); i += 2; continue
            if c == '"':
                in_str = False
            i += 1; continue
        if c == '"':
            in_str = True; out.append(c); i += 1; continue
        if text.startswith("//", i):
            j = text.find("\n", i); i = n if j < 0 else j; continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2); i = n if j < 0 else j + 2; continue
        out.append(c); i += 1
    s = re.sub(r",\s*([}\]])", r"\1", "".join(out))
    return json.loads(s)


# ---------------------------------------------------------------------------------------------
# Extract a server's identity, without secrets

NPM_RUNNERS = {"npx", "pnpx", "bunx", "npm", "pnpm", "yarn", "bun"}
PY_RUNNERS = {"uvx", "uv", "pipx", "pip"}
PKG_RX = re.compile(r"^(@[a-z0-9][\w.-]*/)?[a-z0-9][\w.-]*(@[\w.^~<>=*-]+)?$", re.I)


def strip_version(p):
    if p.startswith("@"):
        scope, _, rest = p.partition("/")
        return scope + "/" + rest.split("@")[0]
    return p.split("@")[0].split("==")[0]


def package_from(command, args):
    base = os.path.basename(str(command or "")).lower().removesuffix(".exe").removesuffix(".cmd")
    args = [str(a) for a in (args or []) if isinstance(a, (str, int, float))]
    flags_with_value = {"--from", "--with", "-p", "--package", "--python", "-e", "--env", "--name", "-v", "--volume", "--network"}
    if base in NPM_RUNNERS or base in PY_RUNNERS:
        skip = False
        cand = [a for a in args if a not in ("exec", "dlx", "x", "run", "tool", "--yes", "-y", "-q", "--quiet")]
        for k, a in enumerate(cand):
            if skip:
                skip = False; continue
            if a in ("--from", "-p", "--package"):
                if k + 1 < len(cand) and PKG_RX.match(cand[k + 1]):
                    return ("npm" if base in NPM_RUNNERS else "pypi", strip_version(cand[k + 1]))
            if a in flags_with_value:
                skip = True; continue
            if a.startswith("-"):
                continue
            if PKG_RX.match(a):
                return ("npm" if base in NPM_RUNNERS else "pypi", strip_version(a))
            return ("npm" if base in NPM_RUNNERS else "pypi", None)
        return ("npm" if base in NPM_RUNNERS else "pypi", None)
    if base in ("docker", "podman"):
        skip = False
        for a in args:
            if skip:
                skip = False; continue
            if a in ("run", "--rm", "-i", "-t", "-it", "--init"):
                continue
            if a in flags_with_value or a in ("-e", "--env", "-v", "--volume", "--network", "--name", "-p", "--mount", "--env-file"):
                skip = True; continue
            if a.startswith("-"):
                continue
            return ("oci", a.split("@")[0])
        return ("oci", None)
    if base in ("python", "python3", "node", "deno", "java", "dotnet", "go", "cargo"):
        # local script: only the extension and file name (no path) are kept
        for a in args:
            if a == "-m":
                continue
            if not a.startswith("-"):
                return ("local", os.path.basename(a)[:80])
        return ("local", None)
    if base:
        return ("binary", base[:80])
    return ("unknown", None)


def url_identity(u):
    try:
        p = urllib.parse.urlsplit(str(u))
    except Exception:
        return None
    if not p.hostname:
        return None
    host = p.hostname.lower()
    if host in ("localhost", "127.0.0.1", "0.0.0.0") or host.endswith(".local"):
        return {"host": "local", "path": None}
    path = re.sub(r"/[A-Za-z0-9_-]{24,}(?=/|$)", "/:id", p.path or "/")  # identifiants longs = possibles secrets
    return {"host": host, "path": path[:120]}


def extract(doc, key):
    servers = doc.get(key)
    if servers is None and key == "servers":
        servers = (doc.get("mcp") or {}).get("servers")
    if servers is None:
        servers = doc.get("mcpServers") or doc.get("servers")
    if not isinstance(servers, dict):
        return None
    out = []
    for name, cfg in servers.items():
        if not isinstance(cfg, dict):
            continue
        rec = {"key": str(name)[:80], "disabled": bool(cfg.get("disabled") or cfg.get("enabled") is False)}
        url = cfg.get("url") or cfg.get("serverUrl") or cfg.get("httpUrl")
        if url:
            t = str(cfg.get("type") or cfg.get("transport") or "http").lower()
            rec.update({"transport": "sse" if "sse" in t else "http", "kind": "remote", "id": url_identity(url)})
        else:
            kind, pkg = package_from(cfg.get("command"), cfg.get("args"))
            rec.update({"transport": "stdio", "kind": kind, "id": pkg})
        out.append(rec)
    return out


# ---------------------------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--queries", default=",".join(QUERIES))
    ap.add_argument("--max-files", type=int, default=0)
    a = ap.parse_args()

    done = set()
    if os.path.exists(a.out):
        for l in open(a.out):
            try:
                done.add(json.loads(l)["id"])
            except Exception:
                pass
    fout = open(a.out, "a")
    n_new = 0
    for qname in a.queries.split(","):
        query, key = QUERIES[qname]
        for sl in SIZE_SLICES:
            for page in range(1, 11):
                time.sleep(SEARCH_PAUSE)
                res = search(f"{query} size:{sl}", page)
                items = (res or {}).get("items") or []
                total = (res or {}).get("total_count", 0)
                print(f"[{qname} size:{sl} p{page}] {len(items)} / {total}", file=sys.stderr)
                for it in items:
                    repo = it["repository"]["full_name"]; path = it["path"]
                    fid = hashlib.sha256(f"{repo}/{path}".encode()).hexdigest()[:16]
                    if fid in done:
                        continue
                    done.add(fid)
                    ref = (it.get("url") or "").split("ref=")[-1] or "HEAD"
                    text = fetch_file(repo, path, ref)
                    rec = {"id": fid, "client": qname, "fork": bool(it["repository"].get("fork")),
                           "example_path": bool(EXAMPLE_HINT.search(path)), "servers": None, "error": None}
                    if text is None:
                        rec["error"] = "fetch"
                    else:
                        try:
                            rec["servers"] = extract(parse_jsonc(text), key)
                        except Exception as e:
                            rec["error"] = "parse"
                    rec["n_servers"] = len(rec["servers"] or [])
                    fout.write(json.dumps(rec, ensure_ascii=False) + "\n"); fout.flush()
                    n_new += 1
                    if a.max_files and n_new >= a.max_files:
                        print(f"stopping: {n_new} files", file=sys.stderr); return
                if len(items) < 100 or page * 100 >= min(total, 1000):
                    break
    print(f"done: {n_new} new files in {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
