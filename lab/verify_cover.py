"""Reproduce the fixed finite claim using divisor pairs rather than the model.
Run: python lab/verify_cover.py [--csv PATH] [--rebuild-core]
"""
import argparse
import json
import sys
from math import comb
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from lab.cover import N, POOL, columns, incidence, family, get_spf, witness, samples, certify


def require(ok, label):
    if not ok:
        raise ArithmeticError(label)


def exclusions(rows):
    """Exhaust every 7- and 8-combination using column intersections on the small core."""
    bits=columns(rows,32)
    winners=[]
    counts=[0,0]
    least=len(rows)+1
    def walk(start, left, seq):
        nonlocal least
        if len(seq)==6:
            for j in range(start,32):
                a=left & bits[j]
                counts[0]+=1
                least=min(least,a.bit_count())
                counts[1]+=31-j
                for b in range(j+1,32):
                    if not a & bits[b]:
                        winners.append(seq+(j+1,b+1))
            return
        for j in range(start,32-(6-len(seq))):
            walk(j+1,left & bits[j],seq+(j+1,))
    walk(0,(1<<len(rows))-1,())
    require(counts==[comb(32,7),comb(32,8)],"combination count")
    return least,winners


def rebuild():
    rows=incidence()
    selected=dict(rows[:400])
    # A seven-set may be extended in 25 ways, so four eight-sets rule it out.
    all_eight=family(N)
    while True:
        least,extra=exclusions(list(selected.items()))
        if extra==all_eight:
            break
        for seq in extra:
            if seq in all_eight:
                continue
            mask=sum(1<<(j-1) for j in seq)
            n,h=next((n,h) for n,h in rows if not mask & h)
            selected[n]=h
    target=HERE/"blocking.json"
    target.write_text(json.dumps(sorted(selected)),encoding="ascii")
    print("Blocking samples:",len(selected),"min 7 misses on core:",least,flush=True)


def verify(csv_path=None):
    core=json.loads((HERE/"blocking.json").read_text(encoding="ascii"))
    require(len(set(core))==len(core) and all(n in samples(1,N) for n in core),"core domain")
    spf=get_spf(8_173_201)
    rows=[(n,sum(1<<(j-1) for j in POOL if witness(n,j,spf))) for n in core]
    least,accepted=exclusions(rows)
    require(least>0 and len(accepted)==4,"core lower bound")
    print("All possible eight-sets on blocking samples:",accepted,flush=True)
    # Verify all four positive constructions, then the obstruction for each.
    records=json.loads((HERE/"cover_run.json").read_text(encoding="utf8"))["rounds"]
    facts=next(r["result"] for r in records if r["action"]=="frontier" and r["args"]["end"]==5000000)
    require([list(s) for s in accepted]==[r["order"] for r in facts["families"]],"reported sets")
    failures=[]
    for seq in accepted:
        fail=next(n for n in samples(1,5_000_000) if not any(witness(n,j,spf) for j in seq))
        require(fail>N,"in-sample miss")
        failures.append(fail)
    require(failures==[r["first"] for r in facts["families"]],"first failures")
    require(max(failures)==1911121,"boundary")
    nine=next(r["args"]["order"] for r in records if r["action"]=="certify"
              and r["args"]["limit"]==5000000 and not r["result"]["uncovered"])
    require(len(nine)==9,"nine distinct offsets")
    if csv_path:
        with Path(csv_path).open("x",encoding="ascii",newline="") as fp:
            proof=certify(nine,8_173_200,fp)
    else:
        proof=certify(nine,8_173_200)
    require(proof["uncovered"]==0,"failed nine-set")
    n=8_173_201
    valid=[j for j in POOL if witness(n,j,spf)]
    require(not set(valid).intersection(nine) and 27 in valid,"fixed-set counterexample")
    print("First misses of eight-sets:",failures)
    print("Nine-set:",nine,proof)
    print("Valid alternatives at",n,valid,witness(n,27,spf))
    print("PASS: fixed pool 1..32; minimum 8 for 1000000..1911120, 9 for 1911121..8173200.")


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--csv")
    cli.add_argument("--rebuild-core",action="store_true")
    args=cli.parse_args()
    if args.rebuild_core:
        rebuild()
    verify(args.csv)

