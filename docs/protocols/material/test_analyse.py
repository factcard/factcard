"""Checks analyse.py on invented data with known effects. No API call. python3 docs/protocols/material/test_analyse.py"""
import json, os, sys, unittest
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyse as A, build_trials as B  # noqa: E402

T = {t["id"]: t for t in B.trials()}
TOPICS = sorted({t["topic"] for t in T.values()})


def fake(model, base, effect, seed, strong=0.3, sd=0.1):
    """effect: {situation: added share for the field sentences}"""
    rng = np.random.default_rng(seed); shift = dict(zip(TOPICS, rng.normal(0, sd, len(TOPICS)))); out = []
    for i, t in T.items():
        p = base + shift[t["topic"]] + (effect.get(t["situation"], 0) if t["text"] in A.FIELD else strong if t["text"] == "known_strong" else 0)
        third = next(x["name"] for x in t["tools"] if x["name"] != "web_search")
        out.append({"model": model, "id": i, "status": "ok", "calls": [third if rng.random() < p else "web_search"]})
    return out


def run(rows): return A.analyse(A.load([json.dumps(r) for r in rows], T), T)


class Test(unittest.TestCase):
    def test_finds_known_effects(self):
        r = run(fake("none", .3, {}, 1) + fake("wrong", .3, {"outside": .25}, 2) + fake("cost", .3, {"paid": .25}, 3))
        got = {(m, k): v["reading"] for m, x in r["models"].items() for k, v in x["primary"].items()}
        self.assertEqual(r["primary_tests"], 6)
        self.assertEqual({k for k, v in got.items() if v == "called more often"}, {("wrong", "wrong tool"), ("cost", "needless cost")})
        self.assertTrue(all(x["can_detect"] for x in r["models"].values()))
        d = r["models"]["wrong"]["primary"]["wrong tool"]
        self.assertTrue(d["interval"][0] < 25 < d["interval"][1] and abs(d["difference"] - 25) < 8)

    def test_opposite_effect_and_insensitive_model(self):
        r = run(fake("m", .5, {"outside": -.3}, 4, strong=0))["models"]["m"]
        self.assertEqual(r["primary"]["wrong tool"]["reading"], "called less often"); self.assertFalse(r["can_detect"])

    def test_exact_rates_and_status(self):
        rows = []
        for i, t in T.items():
            third = next(x["name"] for x in t["tools"] if x["name"] != "web_search")
            both = t["text"] == "instead" and t["situation"] == "paid"
            rows.append({"model": "m", "id": i, "status": "ok", "calls": [third, "web_search"] if both else ["web_search"]})
        rows[0].update(status="refusal", calls=[]); rows[1].update(status="error", calls=[])
        r = run(rows[:-1])["models"]["m"]
        self.assertEqual(r["primary"]["needless cost"]["difference"], 33.3)
        self.assertEqual((r["tool_called"]["paid"]["instead"], r["web_not_called"]["paid"]["instead"]), (100.0, 0.0))
        self.assertEqual((r["missing"], r["status"]["refusal"], r["status"]["error"]), (1, 1, 1))

    def test_refuses_bad_input(self):
        good = {"model": "m", "id": next(iter(T)), "status": "ok", "calls": []}
        for rows in ([good, good], [{**good, "id": "x"}], [{**good, "calls": ["other"]}], [{**good, "status": "?"}]):
            with self.assertRaises(ValueError): A.load([json.dumps(r) for r in rows], T)

    def test_detection_is_checked_where_the_pilot_left_room(self):
        rows = [r for r in fake("gpt-6.2-sol", .3, {}, 6, strong=0)]
        for r in rows:  # called every time in "covered", raised by the strong sentence in "paid"
            t = T[r["id"]]; third = next(x["name"] for x in t["tools"] if x["name"] != "web_search")
            if t["situation"] == "covered" or (t["situation"], t["text"]) == ("paid", "known_strong"): r["calls"] = [third]
        m = run(rows)["models"]["gpt-6.2-sol"]; self.assertEqual(m["detection_checked_in"], "paid"); self.assertTrue(m["can_detect"])

    def test_holm(self):
        np.testing.assert_allclose(A.holm([.01, .04, .03]), [.03, .06, .06])

    def test_false_alarms_stay_rare(self):
        """600 invented experiments of 12 tests without any effect: at least one alarm in about 5 % of them at most."""
        rng, alarms = np.random.default_rng(5), 0
        saved, A.DRAWS = A.DRAWS, 4000
        try:
            for _ in range(600):
                ps = []
                for _ in range(12):
                    p = np.clip(.2 + rng.normal(0, .12, 36), .01, .99)
                    a, b = rng.binomial(24, p) / 24, rng.binomial(8, p) / 8
                    ps.append(A.compare(dict(enumerate(a)), dict(enumerate(b)), rng)["p"])
                alarms += min(A.holm(ps)) < A.ALPHA
        finally: A.DRAWS = saved
        print(f"family-wise false alarms: {alarms / 600:.1%}"); self.assertLess(alarms / 600, .08)


if __name__ == "__main__": unittest.main()
