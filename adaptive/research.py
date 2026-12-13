"""Deterministic coverage agent. Run from the repository root."""
import json
import sys
from math import gcd
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
from llm_agent.mathcore import factorize, get_spf, step_ok


def witness(n, j, spf):
    """Independent divisor enumeration, keeping only d <= q by symmetry."""
    x = (n + 4*j - 1)//4
    g = gcd(4*x-n, n*x)
    p, q = (4*x-n)//g, n*x//g
    factors = factorize(n, spf)
    for r, e in factorize(x, spf).items():
        factors[r] = factors.get(r, 0) + e
    for r, e in factorize(g, spf).items():
        factors[r] -= e
    ds = [1]
    for r, e in factors.items():
        ds = [d*r**h for d in ds for h in range(2*e+1) if d*r**h <= q]
    for d in ds:
        if (q+d) % p == 0:
            y, z = (q+d)//p, (q+q*q//d)//p
            if 4*x*y*z != n*(x*y+x*z+y*z):
                raise ArithmeticError((n, j))
            return [x, y, z]
    return None


class CoverageAgent:
    def __init__(self, samples, candidates, spf):
        self.pending = set(samples)
        self.options = set(candidates)
        self.spf = spf
        self.trace = []

    def act(self):
        hits = {j: set() for j in self.options}
        for n in self.pending:
            f = factorize(n, self.spf)
            for j in self.options:
                if step_ok(n, j, f, self.spf)[0]:
                    hits[j].add(n)
        best = min(hits, key=lambda j: (-len(hits[j]), j))
        if not hits[best]:
            return False
        self.pending -= hits[best]
        self.options.remove(best)
        self.trace.append(dict(chosen=best, gain=len(hits[best]),
                               remaining=len(self.pending),
                               scores={j: len(s) for j, s in sorted(hits.items())}))
        return True

    def learn(self, budget):
        while self.pending and self.options and len(self.trace) < budget:
            if not self.act():
                break
        return [t["chosen"] for t in self.trace]


def evaluate(samples, order, spf):
    left = set(samples)
    rows = []
    for j in order:
        solved = set()
        for n in left:
            if step_ok(n, j, factorize(n, spf), spf)[0]:
                solved.add(n)
        first = min(solved) if solved else None
        left -= solved
        rows.append(dict(j=j, gain=len(solved), remaining=len(left), example=first,
                         xyz=witness(first, j, spf) if first else None))
    return rows, left


def main():
    spf = get_spf(1000000)
    train = range(25, 200001, 24)
    agent = CoverageAgent(train, range(1, 33), spf)
    order = agent.learn(8)
    test = range(200017, 1000001, 24)
    if test.start != train[-1]+24:
        raise ValueError("split")
    natural = list(range(1, len(order)+1))
    learned, a = evaluate(test, order, spf)
    baseline, b = evaluate(test, natural, spf)
    audit = 0
    for n in test[::100]:
        for j in range(1, 33):
            if step_ok(n, j, factorize(n, spf), spf)[0] != bool(witness(n, j, spf)):
                raise ArithmeticError((n, j))
            audit += 1
    rescue = {}
    for n in sorted(a | b):
        for j in range(1, 257):
            xyz = witness(n, j, spf)
            if xyz:
                rescue[n] = [j, *xyz]
                break
        else:
            rescue[n] = None
    result = dict(train=len(train), test=len(test), trace=agent.trace,
                  learned=learned, baseline=baseline, audit=audit,
                  agent_misses=sorted(a), baseline_misses=sorted(b), rescue=rescue)
    (HERE/"results.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf8")
    print(order, len(train), len(test), audit)
    for rows in (agent.trace, learned, baseline):
        print([r["remaining"] for r in rows])
    print(len(a-b), len(b-a), len(a&b), list(rescue.items())[:3])


if __name__ == "__main__":
    main()
