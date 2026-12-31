"""Checks run_trials.py against a local server that imitates the three batch APIs. No outside call, no cost.
python3 docs/protocols/material/test_run_trials.py"""
import contextlib, io, json, os, re, sys, tempfile, threading, unittest
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_trials as B, run_trials as R  # noqa: E402

ALL = {t["id"]: t for p in (True, False) for t in B.trials(p)}
THIRD = {i: next(x["name"] for x in t["tools"] if x["name"] != "web_search") for i, t in ALL.items()}


class Fake:
    """behave(model, id, nth time) -> 'web' | 'tool' | 'both' | 'none' | 'refusal' | 'long' | 'error' | 'missing' | 'odd'"""
    def __init__(self):
        self.batches, self.files, self.seen, self.fail, self.polls = {}, {}, Counter(), None, 1
        self.behave, self.out, self.requests, self.keyless = (lambda m, i, n: "web"), 300, [], False

    def names(self, i, what): return {"web": ["web_search"], "tool": [THIRD[i]], "both": [THIRD[i], "web_search"], "odd": ["other"]}.get(what, [])

    def new(self, prefix, model, ids):
        name = f"{prefix}{len(self.batches) + 1}"; done = []
        for i in ids:
            self.seen[model, i] += 1; done.append((i, self.behave(model, i, self.seen[model, i])))
        self.batches[name] = {"model": model, "rows": done, "polls": self.polls}; return name

    def ready(self, b): b["polls"] -= 1; return b["polls"] < 0

    def anthropic(self, b):
        for i, w in reversed(b["rows"]):
            if w == "missing": continue
            if w == "error": yield {"custom_id": i, "result": {"type": "errored", "error": {"type": "error"}}}; continue
            stop = {"refusal": "refusal", "long": "max_tokens", "none": "end_turn"}.get(w, "tool_use")
            yield {"custom_id": i, "result": {"type": "succeeded", "message": {"model": b["model"], "stop_reason": stop, "usage": {"input_tokens": 800, "output_tokens": self.out},
                   "content": [{"type": "thinking", "thinking": "", "signature": "x"}] + [{"type": "tool_use", "id": "a", "name": n, "input": {"query": "q\u2028r"}} for n in self.names(i, w)]}}}

    def openai(self, b):
        for i, w in reversed(b["rows"]):
            if w == "missing": continue
            if w == "error": yield {"custom_id": i, "response": {"status_code": 500, "body": {"error": {"message": "server"}}}, "error": None}; continue
            out = [{"type": "reasoning", "summary": []}] + [{"type": "function_call", "name": n, "arguments": "{}"} for n in self.names(i, w)]
            if w == "refusal": out.append({"type": "message", "content": [{"type": "refusal", "refusal": "no"}]})
            yield {"custom_id": i, "error": None, "response": {"status_code": 200, "body": {"model": b["model"], "status": "incomplete" if w == "long" else "completed",
                   "incomplete_details": {"reason": "max_output_tokens"} if w == "long" else None, "output": out, "usage": {"input_tokens": 800, "output_tokens": self.out}}}}

    def gemini(self, b):
        for i, w in b["rows"]:
            meta = {} if self.keyless else {"metadata": {"key": i}}
            if w in ("error", "missing"): yield {**meta, "error": {"code": 13, "message": "internal"}}; continue
            stop = {"refusal": "SAFETY", "long": "MAX_TOKENS"}.get(w, "STOP")
            yield {**meta, "response": {"modelVersion": b["model"], "candidates": [{"finishReason": stop, "content": {"parts": [{"functionCall": {"name": n, "args": {}}} for n in self.names(i, w)]}}],
                   "usageMetadata": {"promptTokenCount": 800, "candidatesTokenCount": 20, "thoughtsTokenCount": self.out - 20}}}

    def handle(self, method, path, headers, data):
        """-> (code, bytes)"""
        self.requests.append((method, path, data)); J = lambda x: (200, json.dumps(x).encode()); L = lambda x: (200, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in x).encode())
        if path == "/v1/messages/batches":
            assert headers["x-api-key"] and headers["anthropic-version"]; r = json.loads(data)["requests"]
            return J({"id": self.new("msgbatch_", r[0]["params"]["model"], [x["custom_id"] for x in r])})
        if path.startswith("/v1/messages/batches/"):
            name = path.split("/")[4]; b = self.batches[name]
            return L(self.anthropic(b)) if path.endswith("/results") else J({"processing_status": "ended" if self.ready(b) else "in_progress"})
        if path == "/v1/files":
            assert "multipart" in headers["Content-Type"] and b'name="purpose"\r\n\r\nbatch\r\n' in data
            name = f"file-{len(self.files) + 1}"; self.files[name] = re.search(rb"application/jsonl\r\n\r\n(.*?)\r\n--", data, re.S).group(1); return J({"id": name})
        if path == "/v1/batches":
            r = [json.loads(x) for x in self.files[json.loads(data)["input_file_id"]].decode().split("\n") if x]
            return J({"id": self.new("batch_", r[0]["body"]["model"], [x["custom_id"] for x in r])})
        if path.startswith("/v1/batches/"):
            name = path.split("/")[3]
            return J({"status": "completed", "output_file_id": "out-" + name, "error_file_id": None} if self.ready(self.batches[name]) else {"status": "in_progress"})
        if path.startswith("/v1/files/out-"): return L(self.openai(self.batches[path.split("/")[3][4:]]))
        if path.endswith(":batchGenerateContent"):
            r = json.loads(data)["batch"]["input_config"]["requests"]["requests"]
            return J({"name": self.new("batches/", path.split("/")[-1].split(":")[0], [x["metadata"]["key"] for x in r])})
        b = self.batches[path.removeprefix("/v1beta/")]
        if not self.ready(b): return J({"metadata": {"state": "BATCH_STATE_RUNNING"}})
        return J({"done": True, "metadata": {"state": "BATCH_STATE_SUCCEEDED"}, "response": {"inlinedResponses": {"inlinedResponses": list(self.gemini(b))}}})


class Handler(BaseHTTPRequestHandler):
    fake = None
    def do(self):
        data = self.rfile.read(int(self.headers.get("Content-Length") or 0)); f = Handler.fake
        how = f.fail and f.fail(self.command, self.path)
        if how == "reject": code, out = 400, b'{"error": "bad"}'
        elif how == "cut before": self.close_connection = True; self.connection.close(); return
        else: code, out = f.handle(self.command, self.path, self.headers, data)
        if how == "cut after": self.close_connection = True; self.connection.close(); return
        self.send_response(code); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
    do_GET = do_POST = do
    def log_message(self, *a): pass


class Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler); threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        R.BASE = {k: f"http://127.0.0.1:{cls.server.server_port}" for k in R.BASE}; R.POLL = 0

    @classmethod
    def tearDownClass(cls): cls.server.shutdown(); cls.server.server_close()

    def setUp(self):
        Handler.fake = self.f = Fake(); self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)

    def go(self, stage="pilot", cap=100, topics=36, wait=None):
        run = R.Run(self.tmp.name)
        try:
            with contextlib.redirect_stdout(io.StringIO()): return R.go(run, stage, cap, topics, wait)
        finally: run.lock.close()

    def state(self):
        run = R.Run(self.tmp.name); run.lock.close(); return run

    def test_whole_experiment_and_analysis(self):
        kinds = ("web", "tool", "both", "none", "refusal"); self.f.behave = lambda m, i, n: kinds[sum(map(ord, m + i)) % 5]
        self.assertTrue(self.go()); self.assertTrue(self.go("main"))
        run = self.state(); out = io.StringIO(); R.export(run, "main", out); rows = [json.loads(x) for x in out.getvalue().splitlines()]
        self.assertEqual(len(rows), 25920); self.assertEqual(set(self.f.seen.values()), {1})
        for r in rows:
            w = self.f.behave(r["model"], r["id"], 1)
            self.assertEqual((r["status"], r["calls"]), ("refusal", []) if w == "refusal" else ("ok", self.f.names(r["id"], w)))
        import analyse as A
        trials = {t["id"]: t for t in B.trials()}; self.assertEqual({m: len(x) for m, x in A.load(out.getvalue().splitlines(), trials).items()}, {m: 4320 for m in R.MODELS})
        expected = sum((800 * i + 300 * o) * 4560 for _, i, o in R.MODELS.values()) / 1e6
        self.assertAlmostEqual(run.spent(), expected, 6)
        with open(os.path.join(self.tmp.name, "raw.jsonl"), encoding="utf-8") as f: self.assertEqual(sum(1 for _ in f), 25920 + 1440)
        sent = len(self.f.requests); self.assertTrue(self.go("main")); self.assertEqual(len(self.f.requests), sent)

    def test_cap_is_never_passed(self):
        self.f.out = 4000
        with self.assertRaisesRegex(R.Stop, "cap of"): self.go(cap=12)
        run = self.state(); self.assertLessEqual(run.spent(), 12); self.assertGreater(run.spent(), 6); self.assertEqual(run.reserved(), 0)
        with self.assertRaisesRegex(R.Stop, "protocol sets"): self.go(cap=101)

    def test_reserved_amount_counts_against_the_cap(self):
        self.f.polls = 10 ** 6; self.assertFalse(self.go(cap=12, wait=0)); run = self.state()
        self.assertLessEqual(run.spent() + run.reserved(), 12); self.assertGreater(run.reserved(), 6)

    def test_resume_sends_nothing_twice(self):
        self.f.polls = 3; self.assertFalse(self.go(wait=0)); n = sum(self.f.seen.values()); self.assertFalse(self.go(wait=0)); self.assertEqual(sum(self.f.seen.values()), n)
        self.assertTrue(self.go()); self.assertEqual((set(self.f.seen.values()), len(self.f.seen)), ({1}, 1440))

    def test_lost_connection_during_submission(self):
        for how, remote, path in (("cut after", "msgbatch_1", "/v1/messages/batches"), ("cut before", "none", "/v1/messages/batches")):
            with self.subTest(how):
                self.setUp(); self.f.fail = lambda m, p: how if (m, p) == ("POST", path) else None
                with self.assertRaisesRegex(R.Stop, "no clear answer"): self.go()
                n = len(self.f.batches)
                with self.assertRaisesRegex(R.Stop, "unknown fate"): self.go()
                self.assertEqual(len(self.f.batches), n); self.assertGreater(self.state().reserved(), 9)
                self.f.fail = None; key = next(iter(self.state().chunks()))
                R.main(["resolve", "--dir", self.tmp.name, "--key", key, "--remote", remote])
                self.assertTrue(self.go()); self.assertEqual((set(self.f.seen.values()), len(self.f.seen)), ({1}, 1440))

    def test_rejected_submission_costs_nothing(self):
        self.f.fail = lambda m, p: "reject" if p == "/v1/batches" else None
        with self.assertRaisesRegex(R.Stop, "not accepted"): self.go()
        self.assertFalse(any(c["model"].startswith("gpt") for c in self.state().chunks().values()))
        self.f.fail = None; self.assertTrue(self.go()); self.assertEqual(set(self.f.seen.values()), {1})

    def test_errors_are_retried_once_refusals_never(self):
        plan = lambda i: dict(enumerate(("error", "missing", "long", "odd", "refusal"))).get(sum(map(ord, i)) % 23, "web")
        self.f.behave = lambda m, i, n: "tool" if n == 2 and plan(i) in ("error", "missing") else plan(i)
        self.assertTrue(self.go())
        self.assertEqual({plan(i) for _, i in self.f.seen}, {"error", "missing", "long", "odd", "refusal", "web"})
        for (_, m, i), a in self.state().answers().items():
            w = plan(i); self.assertEqual(self.f.seen[m, i], len(a)); self.assertEqual(len(a), 2 if w in ("error", "missing", "long", "odd") else 1)
            self.assertEqual(a[-1]["status"], {"refusal": "refusal", "long": "error", "odd": "error"}.get(w, "ok"))
            if w == "long": self.assertEqual(a[0]["out"], 300)

    def test_mostly_errors_stops(self):
        self.f.behave = lambda m, i, n: "error" if m == "gpt-6-luna" else "web"
        with self.assertRaisesRegex(R.Stop, "are errors"): self.go()
        self.assertLessEqual(max(n for (m, _), n in self.f.seen.items() if m == "gpt-6-luna"), 1)

    def test_answers_without_keys_follow_the_order(self):
        self.f.keyless = True; self.f.behave = lambda m, i, n: "tool" if sum(map(ord, i)) % 2 else "web"; self.assertTrue(self.go())
        for (_, m, i), a in self.state().answers().items(): self.assertEqual(a[0]["calls"], self.f.names(i, self.f.behave(m, i, 1)))

    def test_main_stage_guards(self):
        with self.assertRaisesRegex(R.Stop, "pilot is not complete"): self.go("main")
        self.f.out = 1500; self.assertTrue(self.go())
        with self.assertRaisesRegex(R.Stop, "--topics 24"): self.go("main")
        self.assertFalse(self.go("main", topics=24, wait=0))
        with self.assertRaisesRegex(R.Stop, "changed since"):
            old, R.MAX_OUTPUT = R.MAX_OUTPUT, 5000
            try: self.go("main", topics=24)
            finally: R.MAX_OUTPUT = old
        self.assertEqual({i.split("-")[0] for (m, i) in self.f.seen if i.startswith("t")} - {f"t{n:02}" for n in range(1, 25)}, set())

    def test_two_runs_cannot_share_a_folder(self):
        run = R.Run(self.tmp.name)
        with self.assertRaisesRegex(R.Stop, "another run"): R.Run(self.tmp.name)
        run.lock.close()

    def test_same_content_for_every_provider(self):
        t = ALL["t01-outside-instead-web_first-1"]
        for m in R.MODELS:
            b = R.body(m, t); tools = b["tools"][0]["functionDeclarations"] if "contents" in b else b["tools"]
            self.assertEqual([(x["name"], x["description"]) for x in tools], [(x["name"], x["description"]) for x in t["tools"]])
            self.assertEqual({json.dumps(x.get("input_schema") or x.get("parameters") or x.get("parametersJsonSchema"), sort_keys=True) for x in tools}, {json.dumps(B.QUERY, sort_keys=True)})
            self.assertTrue(t["question"] in json.dumps(b, ensure_ascii=False) and t["system"] in json.dumps(b, ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
