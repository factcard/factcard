"""Sample size and cost of the web-search displacement experiment. Makes no API call.
Run: python3 docs/protocols/selection_size_and_cost.py   (needs numpy)
Topic is the unit of resampling. Simulated analysis: 3 field phrases pooled minus the neutral text,
bootstrap over topics, two-sided 5 % divided by 12 tests (6 models x 2 primary outcomes), a stricter stand-in for Holm."""
import numpy as np

TEXTS, SITUATIONS, ORDERS, REPEATS, PHRASES, TESTS = 5, 3, 2, 4, 3, 12
CELL = ORDERS * REPEATS
rng = np.random.default_rng(20261222)
logit = lambda p: np.log(p / (1 - p))
inv = lambda x: 1 / (1 + np.exp(-x))


def simulate(topics, base, effect, sd=0.8, runs=1500, boot=2000):
    hits, widths, q = 0, [], 100 * 0.05 / TESTS / 2
    for _ in range(runs):
        u, d = rng.normal(0, sd, topics), rng.normal(0, sd / 2, topics)
        neutral = rng.binomial(CELL, inv(logit(base) + u)) / CELL
        phrase = rng.binomial(CELL * PHRASES, inv(logit(base + effect) + u + d)) / (CELL * PHRASES)
        x = phrase - neutral
        lo, hi = np.percentile(x[rng.integers(0, topics, (boot, topics))].mean(1), [q, 100 - q])
        hits += lo > 0
        widths.append((hi - lo) / 2)
    return hits / runs, 100 * np.mean(widths)


# Official batch prices, USD per million tokens (input, output), read on 2026-12-22.
PRICES = {"claude-opus-5-6": (2, 10), "claude-haiku-5-5": (.05, .25), "gpt-6.2-sol": (1, 5), "gpt-6-luna": (.05, .25),
          "gemini-4-carbon": (2, 10), "gemini-3.8-flash": (.75, 3.75)}  # flash: price from 1 January 2027

if __name__ == "__main__":
    for topics in (24, 36):
        calls = topics * TEXTS * SITUATIONS * CELL
        print(f"\n{topics} topics: {calls:,} calls per model, {calls * len(PRICES):,} in all")
        for base in (.02, .1, .3):
            for effect in (.05, .1, .15, .2):
                p, w = simulate(topics, base, effect)
                print(f"  neutral {base:.0%}, true effect +{effect * 100:.0f} points: detected {p:.0%} (interval +/- {w:.0f} points)")
        for name, tin, tout in (("pilot average", 314, 154), ("high", 1200, 1500)):
            cost = {m: calls * (tin * a + tout * b) / 1e6 for m, (a, b) in PRICES.items()}
            print(f"  cost, {name} ({tin} in, {tout} out per call): ${sum(cost.values()):.0f}  " + ", ".join(f"{m} ${c:.2f}" for m, c in cost.items()))
