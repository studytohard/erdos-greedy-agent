"""Supplement the three model sessions with exact 9 -> 10 -> 11 thresholds.
Run python lab/thresholds.py [--csv ten.csv]. No API and no floating point.
"""
import argparse
import json
import sys
from math import comb
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from lab.cover import POOL, certify, columns, covers, factorize, get_spf, hits, samples, step_ok, witness


def exclude(core, size, limit, spf):
    """Independent check using divisor pairs and every size-element subset."""
    if not core or any(n not in samples(1, limit) for n in core):
        raise ArithmeticError("invalid constraint")
    # Each bit set in a column represents a sample missed by that offset.
    bits = [sum(1 << i for i, n in enumerate(core) if not witness(n, j, spf)) for j in POOL]

    def count(first, k, left):
        if not left:
            raise ArithmeticError("a cover survived the blocking set")
        if k == 1:
            for i in range(first, len(bits)):
                if not (left & bits[i]):
                    raise ArithmeticError("found a covering set")
            return len(bits) - first
        total = 0
        for i in range(first, len(bits) - k + 1):
            total += count(i + 1, k - 1, left & bits[i])
        return total

    checked = count(0, size, (1 << len(core)) - 1)
    if checked != comb(32, size):
        raise ArithmeticError("incomplete count")
    return checked


def threshold(order, first_miss, seed, spf, csv_path=None):
    """Prove coverage to first_miss-1 and impossibility at first_miss."""
    size = len(order)
    if any(witness(first_miss, j, spf) for j in order):
        raise ArithmeticError("reported failure is actually covered")
    if csv_path:
        with Path(csv_path).open("x", newline="", encoding="ascii") as fp:
            upper = certify(order, first_miss - 1, fp)
    else:
        upper = certify(order, first_miss - 1)
    if upper["uncovered"] or upper["verified"] != len(samples(1, first_miss - 1)):
        raise ArithmeticError("reported set fails earlier")
    # Keep only constraints within the new bound. Eliminate surviving candidates
    # with a concrete missed sample. The same sample may exclude many candidates.
    core = {n: hits(n, spf) for n in seed if n <= first_miss}
    core[first_miss] = hits(first_miss, spf)
    rows = sorted(core.items(), key=lambda r: r[1].bit_count())
    candidates = covers(rows, columns(rows, len(POOL)), size)
    initial = len(candidates)
    def masks():
        pairs = [(sum(1 << i for i, s in enumerate(candidates) if j in s), j) for j in POOL]
        return sorted(pairs, key=lambda pair: -pair[0].bit_count())

    # Scan once. Often a single offset shared by every surviving set works.
    index = masks()
    for n in samples(1, first_miss):
        if not candidates:
            break
        pending = (1 << len(candidates)) - 1
        factors = factorize(n, spf)
        for mask, j in index:
            if mask & pending and step_ok(n, j, factors, spf)[0]:
                pending &= ~mask
                if not pending:
                    break
        if pending:
            core[n] = hits(n, spf)
            candidates = [s for i, s in enumerate(candidates) if not (pending >> i) & 1]
            index = masks()
    if candidates:
        raise ArithmeticError(("another set survives", candidates[0]))
    block = sorted(core)
    tested = exclude(block, size, first_miss, spf)
    print(size, first_miss, upper, len(block), tested, flush=True)
    return dict(size=size, first_impossible=first_miss, order=order, upper=upper,
                initial_candidates=initial, combinations=tested, blocking=block)


def run(csv_path=None):
    data = json.loads((HERE / "minimum.json").read_text(encoding="utf8"))
    seed = json.loads((HERE / "large.json").read_text(encoding="utf8"))["blocking"]
    ext = json.loads((HERE / "extension.json").read_text(encoding="utf8"))
    trial = next(r for r in data["rounds"] if r["action"] == "challenge"
                 and len(r["args"]["order"]) == 9 and r["args"]["limit"] == 10000000)
    nine = trial["args"]["order"]
    ten = sorted(nine + [27])
    spf = get_spf(10000000)
    result = [threshold(nine, trial["result"]["first"], seed, spf),
              threshold(ten, ext["plus27"]["first"], seed, spf, csv_path)]
    (HERE / "thresholds.json").write_text(json.dumps(result, indent=2), encoding="ascii")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--csv", help="optional new path for the ten-offset witnesses")
    run(cli.parse_args().csv)

