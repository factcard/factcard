"""Runs test 2 with the runner of test 1 (run_trials.py: same ledger, same resume, same cap logic). Same commands:
python3 run_real.py plan --dir DIR   |   run --dir DIR --stage pilot --cap 15   |   status   |   export --stage main"""
import hashlib, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "material")]
import build_real as B, run_trials as R  # noqa: E402

CAP = 15.0
# Batch prices in dollars per million tokens (input, output), read on 1 January 2027.
MODELS = {"claude-haiku-5-5": ("anthropic", 0.05, 0.25), "gpt-6-luna": ("openai", 0.05, 0.25), "gemini-3.5-flash-lite": ("gemini", 0.15, 1.25)}


def stage_trials(stage, topics=36): return list(B.trials(stage == "pilot"))


def fingerprint(trials):
    """Hash of every request, models and output limit; trial by trial, because the tool lists are long."""
    h = hashlib.sha256(json.dumps([MODELS, R.MAX_OUTPUT], sort_keys=True).encode())
    for m in MODELS:
        for t in trials: h.update(json.dumps([t["id"], R.body(m, t)], sort_keys=True).encode())
    return h.hexdigest()


def projection(run):
    """Cost of the main stage from the pilot's answers. None while the pilot is incomplete."""
    answers, pilot, n, total = run.answers(), stage_trials("pilot"), len(stage_trials("main")), 0
    for model, (_, pi, po) in MODELS.items():
        a = [answers.get(("pilot", model, t["id"])) for t in pilot]
        if not all(a): return None
        total += sum(x[-1]["in"] * pi + x[-1]["out"] * po for x in a) / 1e6 / len(a) * n
    return total


# Groups: 200 trials, because Gemini takes at most 20 MB per request sent this way and one trial weighs about 65 kB.
R.B, R.MODELS, R.MAX_CAP, R.PILOT_LIMIT, R.CHUNK, R.CHUNK_COST = B, MODELS, CAP, CAP, 200, 3.0
R.stage_trials, R.fingerprint, R.projection = stage_trials, fingerprint, projection

if __name__ == "__main__":
    R.main()
