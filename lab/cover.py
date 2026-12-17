"""Finite set cover for first denominators. No API or floating point arithmetic."""
import csv
import sys
from functools import lru_cache
from math import comb
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from adaptive.research import evaluate, factorize, get_spf, step_ok, witness

POOL = tuple(range(1, 33))
N = 1_000_000
OLD = (6, 2, 3, 1, 5, 8, 4, 15)


def bounded(x, lo, hi):
    if type(x) is not int or not lo <= x <= hi:
        raise ValueError(f"integer required in {lo}..{hi}")
    return x


def samples(lo, hi):
    """All n = 24t+1, t >= 1, in (lo, hi]."""
    return range(max(25, lo + 1 + (-lo) % 24), hi + 1, 24)


def hits(n, spf):
    factors = factorize(n, spf)
    return sum(1 << (j-1) for j in POOL if step_ok(n, j, factors, spf)[0])


@lru_cache(maxsize=1)
def incidence():
    spf = get_spf(N)
    return tuple(sorted(((n, hits(n, spf)) for n in samples(1, N)),
                        key=lambda pair: pair[1].bit_count()))


def columns(rows, width):
    # Column j is the bit set of samples NOT covered by j.
    buffers = [bytearray((len(rows)+7)//8) for _ in range(width)]
    for i, (_, row) in enumerate(rows):
        for j, col in enumerate(buffers):
            if not row >> j & 1:
                col[i//8] |= 1 << (i%8)
    return [int.from_bytes(c, 'little') for c in buffers]


def covers(rows, bits, k):
    """Branch on a missed row. Assign each solution to its first covering option.
    Called in increasing cardinality: a cover of size < k has already been ruled out.
    """
    answers = []
    def branch(pending, unused, selected):
        if not pending:
            answers.append(tuple(sorted(selected)))
            return
        if len(selected) == k or unused.bit_count() < k-len(selected):
            return
        row = (pending & -pending).bit_length()-1
        options = rows[row][1] & unused
        while options:
            bit = options & -options
            j = bit.bit_length()-1
            unused ^= bit
            branch(pending & bits[j], unused, selected+(j+1,))
            options ^= bit
    branch((1 << len(rows))-1, (1 << len(bits))-1, ())
    return sorted(answers)


def closest(bits, count, k):
    """Independent exhaustive k-subset count for the lower bound."""
    best = count+1
    ties = tested = 0
    first = None
    def visit(start, left, rest, chosen):
        nonlocal best, ties, tested, first
        if rest == 1:
            tested += len(bits)-start
            for j in range(start, len(bits)):
                value = (left & bits[j]).bit_count()
                if value < best:
                    best, ties, first = value, 0, chosen+(j+1,)
                if value == best:
                    ties += 1
            return
        for j in range(start, len(bits)-rest+1):
            visit(j+1, left & bits[j], rest-1, chosen+(j+1,))
    visit(0, (1 << count)-1, k, ())
    if tested != comb(len(bits), k):
        raise ArithmeticError("incomplete enumeration")
    return dict(k=k, examined=tested, min_misses=best, ties=ties, example=list(first))


@lru_cache(maxsize=12)
def family(limit):
    rows = [(n, h) for n, h in incidence() if n <= limit]
    bits = columns(rows, len(POOL))
    for k in range(1, 9):
        solutions = covers(rows, bits, k)
        if solutions:
            return solutions
    raise ValueError("no cover of size <= 8")


def validate_limit(limit):
    bounded(limit, 100000, N)
    if limit % 100000:
        raise ValueError("limit must be a multiple of 100000")


@lru_cache(maxsize=12)
def optimum(limit):
    solutions = family(limit)
    rows = [(n, h) for n, h in incidence() if n <= limit]
    bits = columns(rows, len(POOL))
    k = len(solutions[0])
    lower = closest(bits, len(rows), k-1)
    if lower["min_misses"] == 0:
        raise ArithmeticError("lower bound failed")
    common = set.intersection(*map(set, solutions))
    def score(order):
        mask = (1 << len(rows))-1
        for j in order:
            mask &= bits[j-1]
        return mask.bit_count()
    greedy = []
    while len(greedy) < k:
        greedy.append(min((j for j in POOL if j not in greedy),
                          key=lambda j: (score(greedy+[j]), j)))
    if any(score(s) for s in solutions):
        raise ArithmeticError("incomplete cover")
    return dict(limit=limit, count=len(rows), minimum=k, lower=lower,
                number=len(solutions), common=sorted(common), sets=list(map(list,solutions[:8])),
                truncated=len(solutions)>8, natural=score(POOL[:k]), original=score(OLD[:k]),
                greedy=score(greedy), greedy_set=greedy)


def pattern(limit, mod, residue, minimum):
    """Test a universal modular claim against ALL minimum covers, not a preview."""
    validate_limit(limit)
    bounded(mod, 2, 32)
    bounded(residue, 0, mod-1)
    bounded(minimum, 1, 8)
    solutions = family(limit)
    counts = [sum(j % mod == residue for j in s) for s in solutions]
    bad = [i for i,c in enumerate(counts) if c < minimum]
    return dict(total=len(counts), passing=len(counts)-len(bad), least=min(counts),
                most=max(counts), counterexample=list(solutions[bad[0]]) if bad else None)


def missing(order, lo, hi):
    return sorted(evaluate(samples(lo, hi), order, get_spf(hi))[1])


@lru_cache(maxsize=4)
def frontier(end):
    """Every larger eight-cover must be one of the million-prefix covers."""
    bounded(end, N+1, 5_000_000)
    spf = get_spf(end)
    records = []
    for seq in family(N):
        misses = missing(seq, N, end)
        if any(witness(n,j,spf) for n in misses for j in seq):
            raise ArithmeticError("divisor cross-check failed")
        repairs = [j for j in POOL if j not in seq and misses
                   and all(witness(n,j,spf) for n in misses)]
        records.append(dict(order=list(seq), first=min(misses,default=None),
                            misses=len(misses), single_additions=repairs))
    first = None if any(r["first"] is None for r in records) else max(r["first"] for r in records)
    result = dict(end=end, families=records, first_impossible=first)
    if first:
        survivor=next(r for r in records if r["first"]==first)
        fix=next((j for j in POOL if witness(first,j,spf)),None)
        if fix:
            result["nine_at_boundary"]=survivor["order"]+[fix]
    if first and any(r["single_additions"] for r in records):
        result["minimum_at_end"]=9
    return result


def verify_order(order):
    if not isinstance(order,list) or not 1 <= len(order) <= 16:
        raise ValueError("order must contain 1..16 offsets")
    if len(set(bounded(j,1,32) for j in order)) != len(order):
        raise ValueError("duplicate offset")


def certify(order, limit, output=None):
    """Produce exact integer witnesses, avoiding the residue-set decision algorithm."""
    bounded(limit,25,10_000_000)
    verify_order(order)
    spf=get_spf(limit)
    ok=0
    absent=[]
    writer=csv.writer(output) if output is not None else None
    if writer:
        writer.writerow(["n","j","x","y","z"])
    for n in samples(1,limit):
        for j in order:
            xyz=witness(n,j,spf)
            if xyz:
                x,y,z=xyz
                if min(x,y,z)<1 or x!=(n-1)//4+j or 4*x*y*z!=n*(x*y+x*z+y*z):
                    raise ArithmeticError(n)
                if writer:
                    writer.writerow([n,j,x,y,z])
                ok+=1
                break
        else:
            absent.append(n)
    return dict(verified=ok, uncovered=len(absent), first=min(absent,default=None))


def execute(action, **a):
    if action=="synthesize":
        from lab.refine import refine
        import json
        # Only reuse input constraints. The result must be computed again.
        seed=json.loads(Path(__file__).with_name("large.json").read_text(encoding="utf8"))["blocking"]
        answer,block=refine(10000000,seed,[4,6,7,8,10,12,15,18,27,30])
        return dict(**answer,blocking_count=len(block))
    if action=="optimize":
        validate_limit(a["limit"])
        return optimum(**a)
    if action=="pattern":
        return pattern(**a)
    if action=="frontier":
        bounded(a["end"],N+1,5_000_000)
        return frontier(**a)
    if action=="certify":
        return certify(**a)
    if action=="inspect":
        n=bounded(a["n"],25,12_000_000)
        if n%24!=1:
            raise ValueError("n must be 1 mod 24")
        spf=get_spf(n)
        pairs=[(j,xyz) for j in POOL if (xyz:=witness(n,j,spf))]
        return dict(n=n,valid_offsets=[j for j,_ in pairs],
                    example=list(min(pairs,key=lambda pair:max(pair[1]))) if pairs else None)
    if action=="challenge":
        verify_order(a["order"])
        lo=bounded(a["lo"],N,11_999_999)
        hi=bounded(a["limit"],lo+1,12_000_000)
        ns=samples(lo,hi)
        if not ns:
            raise ValueError("no eligible samples")
        miss=missing(a["order"],lo,hi)
        return dict(count=len(ns),uncovered=len(miss),first=min(miss,default=None),examples=miss[:6])
    raise ValueError("bad action")


SCHEMA={"synthesize":set(),"inspect":{"n"},"optimize":{"limit"},"pattern":{"limit","mod","residue","minimum"},
        "frontier":{"end"},"certify":{"order","limit"},"challenge":{"order","lo","limit"}}

