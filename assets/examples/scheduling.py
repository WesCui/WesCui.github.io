"""Six small scheduling examples. Python 3, no model or third-party packages."""
from math import exp, isclose

def efficiency():
    for name, slots in {"A": [(10, 1), (9, 9)], "B": [(3, 1), (27, 9)]}.items():
        avg = sum(bits / energy for bits, energy in slots) / len(slots)
        total = sum(b for b, _ in slots) / sum(e for _, e in slots)
        print("efficiency", name, avg, total)
        assert isclose(total, {"A": 1.9, "B": 3}[name])

def pooling():
    for pads in (0, 2, 6):
        weights = [exp(s) for s in [0, 0] + [0] * pads]
        values = [2, 6] + [0] * pads
        numerator = sum(w * v for w, v in zip(weights, values))
        naive, masked = numerator / sum(weights), numerator / sum(weights[:2])
        print("pooling", pads, naive, masked)
        assert masked == 4 and naive == 8 / (2 + pads)

def policy():
    # Weights proportional to exp(logit) for actions A, B, C.
    weights = [2, 1, 7]
    old = weights[0] / sum(weights[:2])
    for legal in [(0, 1), (0, 1, 2), (0, 2)]:
        new = weights[0] / sum(weights[i] for i in legal)
        print("policy", legal, f"p={new:.4f}", f"ratio={new / old:.4f}")
        if legal == (0, 1):
            assert isclose(new / old, 1)

def advantage():
    for name, terminal, reset in [("end", True, True),
                                  ("cut", False, True),
                                  ("continue", False, False)]:
        delta = 2 + 0.9 * (not terminal) * 10 - 7
        adv = delta + 0.9 * 0.8 * (not reset) * 5
        print("advantage", name, round(delta, 2), round(adv, 2))
        assert isclose(adv, {"end": -5, "cut": 4, "continue": 7.6}[name])

def durations():
    gamma = 0.9
    for duration in [1, 2, 4]:
        rewards = [1] * duration
        discounted = sum(gamma**i * r for i, r in enumerate(rewards))
        target = discounted + gamma**duration * 8
        check = 8
        for r in reversed(rewards):
            check = r + gamma * check
        assert isclose(target, check)
        print("duration", duration, f"{discounted:.4f}", f"{target:.4f}",
              f"one_discount={discounted + gamma * 8:.4f}")

def candidates():
    scores = [(10, 9, 1), (10, 9, 0), (10, 2, 1), (10, 1, 0)]
    for name, pairs in {"X": ["BC", "BC", "AC", "AB"],
                        "Y": ["AC", "AB", "BC", "BC"]}.items():
        gaps = [max(row) - max(row["ABC".index(a)] for a in pair)
                for row, pair in zip(scores, pairs)]
        print("candidates", name, gaps, gaps.count(0) / len(gaps),
              sum(gaps) / len(gaps))
        assert sum(gaps) == {"X": 2, "Y": 17}[name]

if __name__ == "__main__":
    for example in (efficiency, pooling, policy, advantage, durations, candidates):
        example()
