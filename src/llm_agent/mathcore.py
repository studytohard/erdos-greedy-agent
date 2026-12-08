"""Certified math tools for the LLM research agent.

The LLM may choose which tool to call and how to interpret the output, but every
numeric claim returned by these tools is computed here and can be re-checked.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import gcd, isqrt
from typing import Dict, Iterable, List, Optional, Sequence, Tuple


# ---------------------------------------------------------------------------
# Factorization and SPF
# ---------------------------------------------------------------------------

_SPF: List[int] = [0, 1]


def spf_sieve(n: int) -> List[int]:
    spf = list(range(n + 1))
    if n >= 1:
        spf[0] = 0
        spf[1] = 1
    for i in range(2, isqrt(n) + 1):
        if spf[i] == i:
            for j in range(i * i, n + 1, i):
                if spf[j] == j:
                    spf[j] = i
    return spf


def get_spf(n: int) -> List[int]:
    global _SPF
    if len(_SPF) <= n:
        _SPF = spf_sieve(n)
    return _SPF


def factorize(n: int, spf: Optional[Sequence[int]] = None) -> Dict[int, int]:
    if n < 1:
        raise ValueError(n)
    out: Dict[int, int] = {}
    if spf is not None and n < len(spf):
        while n > 1:
            p = int(spf[n])
            if p == n:
                out[p] = out.get(p, 0) + 1
                break
            e = 0
            while n % p == 0:
                n //= p
                e += 1
            out[p] = out.get(p, 0) + e
        return out
    d = 2
    while d * d <= n:
        while n % d == 0:
            out[d] = out.get(d, 0) + 1
            n //= d
        d += 1 if d == 2 else 2
    if n > 1:
        out[n] = out.get(n, 0) + 1
    return out


# ---------------------------------------------------------------------------
# Greedy step certificate
# ---------------------------------------------------------------------------

@dataclass
class StepCertificate:
    n: int
    j: int
    x: int
    a: int
    p: int
    q: int
    factors: Dict[int, int]
    residues: List[int]
    success: bool

    def to_dict(self) -> dict:
        return {
            "n": self.n, "j": self.j, "x": self.x, "a": self.a,
            "p": self.p, "q_mod_p": self.q % self.p if self.p else 0,
            "reachable_size": len(self.residues),
            "success": self.success,
        }


def step_ok(n: int, j: int, fn: Dict[int, int], spf: Sequence[int]) -> Tuple[bool, int, int, int, int]:
    x = (n + 4 * j - 1) // 4
    a = 4 * j - 1
    b = n * x
    g = gcd(a, b)
    p = a // g
    if p == 1:
        return True, x, a, p, b
    q = b // g
    f = dict(fn)
    for ell, e in factorize(x, spf).items():
        f[ell] = f.get(ell, 0) + e
    for ell, e in factorize(g, spf).items():
        f[ell] -= e
        if f[ell] == 0:
            del f[ell]
    reachable = {1}
    for ell, e in f.items():
        powers = [pow(ell, h, p) for h in range(-e, e + 1)]
        reachable = {(s * m) % p for s in reachable for m in powers}
        if len(reachable) == p:
            break
    return (p - 1) in reachable, x, a, p, q


def step_certificate(n: int, j: int, spf: Optional[Sequence[int]] = None) -> StepCertificate:
    if n % 4 != 1:
        raise ValueError("step certificate requires n == 1 mod 4")
    spf = spf or get_spf(n)
    x = (n + 4 * j - 1) // 4
    a = 4 * j - 1
    b = n * x
    g = gcd(a, b)
    p, q = a // g, b // g
    f = factorize(n, spf)
    for ell, e in factorize(x, spf).items():
        f[ell] = f.get(ell, 0) + e
    for ell, e in factorize(g, spf).items():
        f[ell] -= e
        if f[ell] == 0:
            del f[ell]
    if p == 1:
        return StepCertificate(n, j, x, a, p, q, f, [1], True)
    reachable = {1}
    for ell, e in f.items():
        powers = [pow(ell, h, p) for h in range(-e, e + 1)]
        reachable = {(s * m) % p for s in reachable for m in powers}
        if len(reachable) == p:
            break
    return StepCertificate(n, j, x, a, p, q, f, sorted(reachable),
                           (p - 1) in reachable)


def greedy_index(n: int, spf: Optional[Sequence[int]] = None, max_steps: int = 4096) -> int:
    if n < 2:
        raise ValueError(n)
    if n % 4 != 1 or n % 3 == 0:
        return 1
    spf = spf or get_spf(n)
    fn = factorize(n, spf)
    for j in range(1, max_steps + 1):
        if step_ok(n, j, fn, spf)[0]:
            return j
    raise RuntimeError(n)


def greedy_witness(n: int, spf: Optional[Sequence[int]] = None) -> Tuple[int, int, int, int, int, int]:
    spf = spf or get_spf(n)
    j = greedy_index(n, spf)
    if n % 4 != 1:
        x = n // 4 + 1
        a = 4 * x - n
        b = n * x
        g = gcd(a, b)
        p, q = a // g, b // g
        return j, x, 2 * q, 2 * q, q, p
    cert = step_certificate(n, j, spf)
    if cert.p == 1:
        return j, cert.x, 2 * cert.q, 2 * cert.q, cert.q, 1
    p, q = cert.p, cert.q
    divisors = [1]
    for ell, e in cert.factors.items():
        divisors = [d * ell ** k for d in divisors for k in range(2 * e + 1)]
    best = None
    for d in divisors:
        if d > q or (d + q) % p:
            continue
        y = (q + d) // p
        z = (q + q * q // d) // p
        if y < cert.x or z < y:
            continue
        if best is None or z < best[0]:
            best = (z, y, d)
    if best is None:
        raise RuntimeError((n, j))
    z, y, d = best
    assert Fraction(1, cert.x) + Fraction(1, y) + Fraction(1, z) == Fraction(4, n)
    return j, cert.x, y, z, d, p


# ---------------------------------------------------------------------------
# Range scan
# ---------------------------------------------------------------------------

@dataclass
class ScanResult:
    limit: int
    distribution: Dict[int, int]
    records: List[Tuple[int, int]]
    failures: List[int]
    seconds: float
    ks: bytearray


def scan(n_max: int) -> ScanResult:
    import time
    t0 = time.time()
    spf = get_spf(n_max)
    ks = bytearray(n_max + 1)
    dist: Dict[int, int] = {}
    records: List[Tuple[int, int]] = []
    failures: List[int] = []
    maxk = 0
    for n in range(2, n_max + 1):
        if n % 4 != 1 or n % 3 == 0:
            k = 1
        else:
            fn = factorize(n, spf)
            j = 1
            while not step_ok(n, j, fn, spf)[0]:
                j += 1
            k = j
        ks[n] = k
        dist[k] = dist.get(k, 0) + 1
        if k > 1:
            failures.append(n)
        if k > maxk:
            maxk = k
            if k > 1:
                records.append((n, k))
    return ScanResult(n_max, dist, records, failures, time.time() - t0, ks)


# ---------------------------------------------------------------------------
# Higher-level tools
# ---------------------------------------------------------------------------

def all_pf_residue(m: int, mod: int, residue: int, spf: Sequence[int]) -> bool:
    return all(p % mod == residue for p in factorize(m, spf))


def condition_holds(n: int, cond: dict, spf: Sequence[int]) -> bool:
    obj = n if cond.get("object") == "n" else (n + 3) // 4
    if obj < 2:
        return False
    return all_pf_residue(obj, int(cond["mod"]), int(cond["residue"]), spf)


def test_rule(conditions: List[dict], limit: int) -> dict:
    res = scan(limit)
    spf = get_spf(limit)
    tp = fp = fn = tn = 0
    first_fp = first_fn = None
    for n in range(2, limit + 1):
        pred = all(condition_holds(n, c, spf) for c in conditions)
        actual = res.ks[n] > 1
        if pred and actual:
            tp += 1
        elif pred and not actual:
            fp += 1
            first_fp = first_fp or n
        elif actual and not pred:
            fn += 1
            first_fn = first_fn or n
        else:
            tn += 1
    return {"limit": limit, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "first_fp": first_fp, "first_fn": first_fn}


def failure_profile(limit: int = 50000, sample: int = 12) -> dict:
    res = scan(limit)
    spf = get_spf(limit)
    by_mod12 = {r: 0 for r in range(12)}
    for n in range(2, limit + 1):
        if res.ks[n] > 1:
            by_mod12[n % 12] += 1
    samples = []
    for n in res.failures[:sample]:
        x0 = (n + 3) // 4
        samples.append({
            "n": n,
            "k": int(res.ks[n]),
            "n_mod_12": n % 12,
            "n_factors": {str(p): e for p, e in factorize(n, spf).items()},
            "x0": x0,
            "x0_factors": {str(p): e for p, e in factorize(x0, spf).items()},
        })
    return {"limit": limit, "failure_count": len(res.failures),
            "by_mod_12": {str(k): v for k, v in by_mod12.items()},
            "samples": samples}


def record_certificate(n: int) -> dict:
    spf = get_spf(n)
    j, x, y, z, d, p = greedy_witness(n, spf)
    if n % 4 != 1:
        return {"n": n, "k": j, "x": x, "y": y, "z": z,
                "max_denominator": z, "chain": []}
    chain = []
    for i in range(1, j + 1):
        c = step_certificate(n, i, spf)
        chain.append({"j": i, "a": c.a, "p": c.p,
                      "reachable_size": len(c.residues),
                      "success": c.success})
    return {"n": n, "k": j, "x": x, "y": y, "z": z,
            "max_denominator": z, "chain": chain}


def height_scan(limit: int = 1000000) -> dict:
    top2 = []
    top3 = []
    count3 = 0
    for n in range(2, limit + 1):
        j, x, y, z, d, p = greedy_witness(n, get_spf(n))
        r2 = z / n ** 2
        r3 = z / n ** 3
        if z > n ** 3:
            count3 += 1
        top2.append((r2, n, j, z))
        top3.append((r3, n, j, z))
        if len(top2) > 200:
            top2 = sorted(top2, reverse=True)[:100]
            top3 = sorted(top3, reverse=True)[:100]
    top2 = sorted(top2, reverse=True)[:6]
    top3 = sorted(top3, reverse=True)[:6]
    rows = []
    for r3v, n, j, z in top3:
        rows.append({"n": n, "k": j, "z": z,
                     "z_over_n2": z / n ** 2,
                     "z_over_n3": r3v,
                     "n_mod_19": n % 19,
                     "n_mod_52": n % 52})
    return {"limit": limit, "count_z_gt_n3": count3,
            "top_z2": [{"n": n, "k": j, "ratio": r} for r, n, j, z in top2],
            "top_z3": rows}
