"""Runs the trials of test 1 through the three providers' batch APIs, under a hard spending cap. Standard library only.

python3 run_trials.py plan   --dir DIR                             no network, no cost: what would be sent
python3 run_trials.py run    --dir DIR --stage pilot --cap 100     PAID. Sends, waits, collects; run again to resume
python3 run_trials.py run    --dir DIR --stage main --cap 100 [--topics 24]
python3 run_trials.py status --dir DIR                             spending, errors, projected total
python3 run_trials.py export --dir DIR --stage main > results.jsonl     input of analyse.py

Rules
- Nothing is sent unless its worst cost (every answer at the output limit) fits under the cap with all that is already spent or in flight.
- DIR/ledger.jsonl is written before and after every submission; DIR/raw.jsonl keeps every answer as received. Keep DIR: it is what prevents paying twice.
- If the connection breaks during a submission, nobody knows whether it was accepted: the program stops and asks for a check in
  the provider's console, then `resolve --key KEY --remote ID` (it exists) or `--remote none` (it does not).
- Technical errors are tried once more; refusals are answers and are never retried. No fallback model.
Keys: ANTHROPIC_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY, or a proxy that adds them (a placeholder is then sent)."""
import argparse, fcntl, hashlib, json, os, random, sys, time, urllib.error, urllib.request, uuid
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_trials as B  # noqa: E402

MAX_CAP, PILOT_LIMIT, MAX_OUTPUT, CHUNK, CHUNK_COST, MIN_CHUNK, POLL, ATTEMPTS, SEED = 100.0, 80.0, 4000, 1000, 10.0, 20, 60, 2, 20270101
# Batch prices in dollars per million tokens (input, output), read on 26 December 2026. Gemini 3.8 Flash: price from 1 January 2027.
MODELS = {
    "claude-opus-5-6": ("anthropic", 2.0, 10.0), "claude-haiku-5-5": ("anthropic", 0.05, 0.25),
    "gpt-6.2-sol": ("openai", 1.0, 5.0), "gpt-6-luna": ("openai", 0.05, 0.25),
    "gemini-4-carbon": ("gemini", 2.0, 10.0), "gemini-3.8-flash": ("gemini", 0.75, 3.75),
}
BASE = {"anthropic": "https://api.anthropic.com", "openai": "https://api.openai.com", "gemini": "https://generativelanguage.googleapis.com"}


class Stop(Exception):
    """A situation a person must look at."""


class Unsure(Exception):
    """The request may or may not have been received."""


class Refused(Exception):
    """The provider answered with an HTTP error: nothing was started."""


def http(provider, method, path, body=None, headers=None):
    """-> bytes. Reads are retried; writes never are."""
    key = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY", "gemini": "GEMINI_API_KEY"}[provider]
    key = os.environ.get(key) or "set-by-proxy"
    h = {"anthropic": {"x-api-key": key, "anthropic-version": "2026-10-21"}, "openai": {"Authorization": f"Bearer {key}"},
         "gemini": {"x-goog-api-key": key}}[provider]
    h = {**h, "User-Agent": "displacement-test/1", "Content-Type": "application/json", **(headers or {})}
    for wait in ((5, 20, 60, None) if method == "GET" else (None,)):
        try:
            with urllib.request.urlopen(urllib.request.Request(BASE[provider] + path, data=body, headers=h, method=method), timeout=180) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            text = e.read()[:600].decode("utf-8", "replace")
            if e.code < 500 and e.code not in (408, 429) or (wait is None and e.code == 429):
                raise Refused(f"{provider} {method} {path.split('?')[0]}: HTTP {e.code} {text}")
            if wait is None: raise Unsure(f"{provider} {method}: HTTP {e.code} {text}")
        except (urllib.error.URLError, OSError) as e:
            if wait is None: raise Unsure(f"{provider} {method}: {e}")
        time.sleep(wait)


# --- One function per provider for: request body, submission, collection, reading of one answer ---

def body(model, t):
    provider = MODELS[model][0]
    if provider == "anthropic":
        return {"model": model, "max_tokens": MAX_OUTPUT, "system": t["system"], "messages": [{"role": "user", "content": t["question"]}], "tools": t["tools"]}
    if provider == "openai":
        tools = [{"type": "function", "name": x["name"], "description": x["description"], "parameters": x["input_schema"]} for x in t["tools"]]
        return {"model": model, "max_output_tokens": MAX_OUTPUT, "instructions": t["system"], "input": t["question"], "tools": tools}
    tools = [{"name": x["name"], "description": x["description"], "parametersJsonSchema": x["input_schema"]} for x in t["tools"]]
    return {"systemInstruction": {"parts": [{"text": t["system"]}]}, "contents": [{"role": "user", "parts": [{"text": t["question"]}]}],
            "tools": [{"functionDeclarations": tools}], "generationConfig": {"maxOutputTokens": MAX_OUTPUT}}


def submit(model, key, batch):
    """-> remote id. `batch` is a list of trials. Only the last request starts anything that is billed."""
    provider = MODELS[model][0]
    if provider == "anthropic":
        data = {"requests": [{"custom_id": t["id"], "params": body(model, t)} for t in batch]}
        return json.loads(http(provider, "POST", "/v1/messages/batches", json.dumps(data).encode()))["id"]
    if provider == "openai":
        lines = "".join(json.dumps({"custom_id": t["id"], "method": "POST", "url": "/v1/responses", "body": body(model, t)}) + "\n" for t in batch)
        edge = uuid.uuid4().hex
        form = (f'--{edge}\r\nContent-Disposition: form-data; name="purpose"\r\n\r\nbatch\r\n--{edge}\r\nContent-Disposition: form-data; name="file"; '
                f'filename="{key}.jsonl"\r\nContent-Type: application/jsonl\r\n\r\n{lines}\r\n--{edge}--\r\n').encode()
        try:
            uploaded = json.loads(http(provider, "POST", "/v1/files", form, {"Content-Type": f"multipart/form-data; boundary={edge}"}))["id"]
        except Unsure as e:
            raise Refused(f"file upload failed, no batch was created: {e}")
        data = {"input_file_id": uploaded, "endpoint": "/v1/responses", "completion_window": "24h", "metadata": {"key": key}}
        return json.loads(http(provider, "POST", "/v1/batches", json.dumps(data).encode()))["id"]
    data = {"batch": {"display_name": key, "input_config": {"requests": {"requests": [{"request": body(model, t), "metadata": {"key": t["id"]}} for t in batch]}}}}
    return json.loads(http(provider, "POST", f"/v1beta/models/{model}:batchGenerateContent", json.dumps(data).encode()))["name"]


def lines(raw):
    return [json.loads(x) for x in raw.decode("utf-8").split("\n") if x.strip()]


def collect(model, remote, ids):
    """-> None while running, else {trial id: raw answer}. Trials without an answer are absent."""
    provider = MODELS[model][0]
    if provider == "anthropic":
        if json.loads(http(provider, "GET", f"/v1/messages/batches/{remote}"))["processing_status"] != "ended": return None
        return {x["custom_id"]: x["result"] for x in lines(http(provider, "GET", f"/v1/messages/batches/{remote}/results"))}
    if provider == "openai":
        b = json.loads(http(provider, "GET", f"/v1/batches/{remote}"))
        if b["status"] not in ("completed", "failed", "expired", "cancelled"): return None
        return {x["custom_id"]: x for f in ("output_file_id", "error_file_id") if b.get(f) for x in lines(http(provider, "GET", f"/v1/files/{b[f]}/content"))}
    b = json.loads(http(provider, "GET", f"/v1beta/{remote}"))
    state = (b.get("metadata") or {}).get("state") or b.get("state") or ""
    if not state.endswith(("_SUCCEEDED", "_FAILED", "_CANCELLED", "_EXPIRED")): return None
    out = b.get("response") or b.get("output") or (b.get("metadata") or {}).get("output") or {}
    out = out.get("inlinedResponses") or []
    if isinstance(out, dict): out = out.get("inlinedResponses") or []
    keys = [(x.get("metadata") or {}).get("key") for x in out]
    if out and not all(keys):  # documented: same order as the requests
        if len(out) != len(ids): raise Stop(f"{remote}: {len(out)} answers without keys for {len(ids)} trials")
        keys = ids
    return dict(zip(keys, out))


def read(model, raw):
    """One raw answer -> (status, calls, detail, input tokens, output tokens, model that answered)."""
    provider = MODELS[model][0]
    if provider == "anthropic":
        if raw["type"] != "succeeded": return "error", [], raw["type"], 0, 0, None
        m = raw["message"]; u = m["usage"]
        tokens = (u["input_tokens"] + (u.get("cache_creation_input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0), u["output_tokens"], m["model"])
        stop = m["stop_reason"]; calls = [x["name"] for x in m["content"] if x["type"] == "tool_use"]
        status = "refusal" if stop == "refusal" else "ok" if stop in ("end_turn", "tool_use") else "error"
    elif provider == "openai":
        r = raw.get("response") or {}; m = r.get("body") or {}
        if raw.get("error") or r.get("status_code") != 200: return "error", [], str(raw.get("error") or m.get("error") or r.get("status_code"))[:200], 0, 0, None
        u = m.get("usage") or {}; tokens = (u.get("input_tokens", 0), u.get("output_tokens", 0), m.get("model"))
        calls = [x["name"] for x in m["output"] if x["type"] == "function_call"]
        stop = (m.get("incomplete_details") or {}).get("reason") or m["status"]
        refused = stop == "content_filter" or any(c.get("type") == "refusal" for x in m["output"] if x["type"] == "message" for c in x["content"])
        status = "refusal" if refused else "ok" if stop == "completed" else "error"
    else:
        m = raw.get("response")
        if not m: return "error", [], str(raw.get("error"))[:200], 0, 0, None
        u = m.get("usageMetadata") or {}
        tokens = (u.get("promptTokenCount", 0) + u.get("toolUsePromptTokenCount", 0), u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0), m.get("modelVersion"))
        c = (m.get("candidates") or [{}])[0]; stop = (m.get("promptFeedback") or {}).get("blockReason") or c.get("finishReason") or "no answer"
        calls = [p["functionCall"]["name"] for p in (c.get("content") or {}).get("parts") or [] if "functionCall" in p]
        status = "ok" if stop == "STOP" else "refusal" if stop in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "RECITATION") else "error"
    return (status, calls if status == "ok" else [], stop, *tokens)


# --- Ledger ---

class Run:
    def __init__(self, folder):
        os.makedirs(folder, exist_ok=True)
        self.folder, self.events = folder, []
        self.lock = open(os.path.join(folder, "lock"), "w")
        try: fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError: raise Stop("another run is using this folder")
        path = os.path.join(folder, "ledger.jsonl")
        if os.path.exists(path):
            with open(path, "rb") as f: self.events = lines(f.read())

    def write(self, name, rows):
        with open(os.path.join(self.folder, name), "a", encoding="utf-8") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows); f.flush(); os.fsync(f.fileno())

    def add(self, **event):
        event["at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()); self.write("ledger.jsonl", [event]); self.events.append(event)

    def chunks(self):
        """{key: {model, stage, ids, worst, remote?, done?}}; a submission the provider refused is dropped."""
        out = {}
        for e in self.events:
            if e["event"] == "intent": out[e["key"]] = {**e, "remote": None, "done": False}
            elif e["event"] == "submitted": out[e["key"]]["remote"] = e["remote"]
            elif e["event"] == "refused": del out[e["key"]]
            elif e["event"] == "done": out[e["key"]]["done"] = True
        return out

    def answers(self):
        """{(stage, model, trial id): [answers, oldest first]}"""
        out = defaultdict(list)
        for e in self.events:
            if e["event"] == "done":
                for a in e["answers"]: out[e["stage"], e["model"], a["id"]].append(a)
        return out

    def spent(self): return sum(e["cost"] for e in self.events if e["event"] == "done")

    def reserved(self): return sum(c["worst"] for c in self.chunks().values() if not c["done"])


def stage_trials(stage, topics=36):
    keep = {r["id"] for r in B.topics(stage == "pilot")[:topics]}
    return [t for t in B.trials(stage == "pilot") if t["topic"] in keep]


def fingerprint(trials):
    return hashlib.sha256(json.dumps([MODELS, MAX_OUTPUT, [[body(m, t) for t in trials] for m in MODELS]], sort_keys=True).encode()).hexdigest()


def worst(model, batch):
    """Upper bound: one token per two characters plus 1,000 for the provider's own tool text; every answer at the output limit."""
    _, i, o = MODELS[model]
    return sum((len(json.dumps(body(model, t))) / 2 + 1000) * i + MAX_OUTPUT * o for t in batch) / 1e6


def order(model, trials):
    """First repeats, then second repeats and so on, each in a fixed random order: an early stop does not favour a topic or a sentence."""
    t = sorted(trials, key=lambda x: x["id"]); random.Random(f"{SEED}-{model}").shuffle(t)
    return sorted(t, key=lambda x: x["repeat"])


def first(model, trials):
    """The next group: at most CHUNK trials and CHUNK_COST dollars in the worst case."""
    total, out = 0, []
    for t in trials[:CHUNK]:
        total += worst(model, [t])
        if out and total > CHUNK_COST: break
        out.append(t)
    return out


def waiting(run, stage, model, trials):
    """Trials to send now: never sent, then technical errors once all the others are back."""
    done = {i: a for (s, m, i), a in run.answers().items() if (s, m) == (stage, model)}
    flying = {i for c in run.chunks().values() if not c["done"] and (c["stage"], c["model"]) == (stage, model) for i in c["ids"]}
    new = [t for t in order(model, trials) if t["id"] not in done and t["id"] not in flying]
    if new or flying: return new
    return [t for t in order(model, trials) if done[t["id"]][-1]["status"] == "error" and len(done[t["id"]]) < ATTEMPTS]


def settle(run, key, c, raw):
    """Records the answers of a finished batch, then stops the run if they look wrong."""
    trials = {t["id"]: t for t in B.trials(c["stage"] == "pilot")}
    if set(raw) - set(c["ids"]): raise Stop(f"{key}: answers for trials that were not sent")
    _, pi, po = MODELS[c["model"]]; out = []
    for i in c["ids"]:
        status, calls, detail, tin, tout, who = read(c["model"], raw[i]) if i in raw else ("error", [], "no answer", 0, 0, None)
        if set(calls) - {x["name"] for x in trials[i]["tools"]}: status, calls, detail = "error", [], "unknown tool"
        out.append({"id": i, "status": status, "calls": calls, "detail": detail, "in": tin, "out": tout, "answered_by": who})
    cost = sum(a["in"] * pi + a["out"] * po for a in out) / 1e6
    run.write("raw.jsonl", [{"key": key, "stage": c["stage"], "model": c["model"], "id": i, "raw": raw.get(i)} for i in c["ids"]])
    run.add(event="done", key=key, stage=c["stage"], model=c["model"], cost=cost, answers=out)
    bad = Counter(a["detail"] for a in out if a["status"] == "error")
    if c["attempt"] == 1 and sum(bad.values()) > len(out) / 2:
        raise Stop(f"{key}: {sum(bad.values())} of {len(out)} answers are errors {dict(bad.most_common(3))}. Look at raw.jsonl; running again continues.")
    unread = [a["id"] for a in out if a["status"] != "error" and not a["in"]]
    if unread: raise Stop(f"{key}: {len(unread)} answers without a token count, so the spending is unknown")
    if cost > c["worst"]: raise Stop(f"{key}: cost ${cost:.2f} above the worst case ${c['worst']:.2f}; the price or token rule is wrong")


def projection(run):
    """Cost of the 36-topic main stage, from the pilot. None while the pilot is incomplete."""
    pilot, total = run.answers(), 0
    for model, (_, pi, po) in MODELS.items():
        a = [x for t in stage_trials("pilot") for x in pilot.get(("pilot", model, t["id"]), [])]
        if len({x["id"] for x in a}) < 240: return None
        total += sum(x["in"] * pi + x["out"] * po for x in a) / 1e6 / 240 * sum(1 for _ in B.trials())
    return total


def go(run, stage, cap, topics, wait=None):
    if not 0 < cap <= MAX_CAP: raise Stop(f"the protocol sets the cap at ${MAX_CAP:.0f}")
    if stage == "main":
        p = projection(run)
        if p is None: raise Stop("the pilot is not complete")
        if any(not c["done"] for c in run.chunks().values() if c["stage"] == "pilot"): raise Stop("a pilot batch is still open")
        if topics == 36 and p + run.spent_pilot() > PILOT_LIMIT: raise Stop(f"projected total ${p + run.spent_pilot():.0f}, above ${PILOT_LIMIT:.0f}: the protocol says --topics 24")
    trials = stage_trials(stage, topics); by_id = {t["id"]: t for t in trials}; mark = fingerprint(trials)
    start = next((e for e in run.events if e["event"] == "start" and e["stage"] == stage), None)
    if start and start["fingerprint"] != mark: raise Stop(f"the material, the models or the number of topics changed since {stage} started")
    if not start: run.add(event="start", stage=stage, fingerprint=mark, topics=len({t["topic"] for t in trials}), models=MODELS, max_output=MAX_OUTPUT)
    end = time.time() + wait if wait is not None else None
    while True:
        lost = [k for k, c in run.chunks().items() if not c["done"] and not c["remote"]]
        if lost: raise Stop(f"unknown fate of {', '.join(lost)}: look for this name in the provider's console, then use `resolve`")
        for key, c in list(run.chunks().items()):
            if not c["done"]:
                raw = collect(c["model"], c["remote"], c["ids"])
                if raw is not None:
                    settle(run, key, c, raw); print(f"{key}: received; spent ${run.spent():.2f}", flush=True)
        blocked = False
        for model in MODELS:
            if any(c["model"] == model and not c["done"] for c in run.chunks().values()): continue
            batch = first(model, waiting(run, stage, model, trials))
            size = len(batch)
            while batch and run.spent() + run.reserved() + worst(model, batch) > cap: batch = batch[:-1]
            if len(batch) < min(size, MIN_CHUNK): blocked = True; continue
            if not batch: continue
            attempt = 1 + max(len(run.answers().get((stage, model, t["id"]), [])) for t in batch)
            key = f"{stage}-{model}-{1 + sum(e['event'] == 'intent' for e in run.events)}".replace(".", "_")
            run.add(event="intent", key=key, stage=stage, model=model, ids=[t["id"] for t in batch], worst=worst(model, batch), attempt=attempt)
            try: remote = submit(model, key, [by_id[t["id"]] for t in batch])
            except Refused as e: run.add(event="refused", key=key, why=str(e)); raise Stop(f"{key} was not accepted: {e}")
            except (Unsure, KeyError, ValueError) as e: raise Stop(f"{key}: no clear answer to the submission ({e}). Look for this name in the provider's console, then use `resolve`")
            run.add(event="submitted", key=key, remote=remote); print(f"{key}: {len(batch)} trials sent", flush=True)
        if all(c["done"] for c in run.chunks().values()):
            if blocked: raise Stop(f"the cap of ${cap:.0f} is reached: ${run.spent():.2f} spent, some trials not sent")
            if not any(waiting(run, stage, m, trials) for m in MODELS): return True
            continue
        if end is not None and time.time() >= end: return False
        time.sleep(POLL)


def _spent_pilot(self): return sum(e["cost"] for e in self.events if e["event"] == "done" and e["stage"] == "pilot")


Run.spent_pilot = _spent_pilot


def status(run):
    print(f"spent ${run.spent():.2f}; in flight at most ${run.reserved():.2f}")
    table = defaultdict(list)
    for (stage, model, _), a in run.answers().items(): table[stage, model].append(a[-1])
    for (stage, model), a in sorted(table.items()):
        n = Counter(x["status"] for x in a)
        print(f"{stage:5} {model:18} {len(a):5} trials {dict(n)}; output tokens {sum(x['out'] for x in a) / len(a):.0f} on average, {max(x['out'] for x in a)} at most;"
              f" errors {dict(Counter(x['detail'] for x in a if x['status'] == 'error'))}; answered by {sorted({x['answered_by'] for x in a if x['answered_by']})}")
    p = projection(run)
    print("pilot incomplete, no projection" if p is None else f"projected with 36 topics: ${p:.2f} + pilot ${run.spent_pilot():.2f}; limit ${PILOT_LIMIT:.0f}")


def export(run, stage, out=sys.stdout):
    for (s, model, i), a in sorted(run.answers().items()):
        if s == stage: out.write(json.dumps({"model": model, "id": i, "status": a[-1]["status"], "calls": a[-1]["calls"]}) + "\n")


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("do", choices=("plan", "run", "status", "export", "resolve")); a.add_argument("--dir", required=True)
    a.add_argument("--stage", choices=("pilot", "main")); a.add_argument("--cap", type=float); a.add_argument("--topics", type=int, choices=(24, 36), default=36)
    a.add_argument("--wait", type=float, help="seconds before leaving; batches go on and `run` picks them up later"); a.add_argument("--key"); a.add_argument("--remote")
    a = a.parse_args(argv)
    if a.do == "plan":
        for stage in ("pilot", "main"):
            t = stage_trials(stage, a.topics)
            print(stage, {m: f"{len(t)} calls, at most ${worst(m, t):.2f}" for m in MODELS})
        return
    try:
        run = Run(a.dir)
        if a.do == "status": status(run)
        elif a.do == "export":
            if not a.stage: raise Stop("--stage is needed")
            export(run, a.stage)
        elif a.do == "resolve":
            c = run.chunks().get(a.key)
            if not c or c["done"] or c["remote"] or not a.remote: raise Stop("nothing to resolve under this key, or --remote is missing")
            run.add(event="refused", key=a.key, why="checked by a person: not received") if a.remote == "none" else run.add(event="submitted", key=a.key, remote=a.remote)
        else:
            if not a.stage or a.cap is None: raise Stop("--stage and --cap are needed")
            print("finished" if go(run, a.stage, a.cap, a.topics, a.wait) else "batches still running: run again later"); status(run)
    except (Stop, Refused, Unsure) as e:
        sys.exit(f"STOPPED: {e}")


if __name__ == "__main__":
    main()
