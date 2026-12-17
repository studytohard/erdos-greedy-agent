"""Exact search with constraint generation on a finite domain."""
import json
import sys
from pathlib import Path
from itertools import combinations

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from lab.cover import POOL, bounded, columns, covers, factorize, get_spf, hits, samples, step_ok, witness


def refine(limit, seed, known, *, progress=False):
    """Start with necessary constraints and add uncovered examples.
    A lower bound proved on a subset is valid for the entire interval.
    """
    bounded(limit, 8_803_369, 10_000_000)
    spf=get_spf(limit)
    pool=set(seed)
    if not all(n in samples(1,limit) for n in pool):
        raise ValueError("blocking input outside interval")
    constraints={n:hits(n,spf) for n in pool}
    history=[]
    for k in range(8,13):
        rejected=0
        while True:
            rows=sorted(constraints.items(),key=lambda a:(a[1].bit_count(),a[0]))
            possible=covers(rows,columns(rows,len(POOL)),k)
            if progress:
                print(k,len(rows),len(possible),flush=True)
            if not possible:
                history.append(dict(k=k,rejected=rejected,blocking=len(rows)))
                break
            selected=min(possible,key=lambda c:(-len(set(c)&set(known)),c))
            # Try late examples first. A successful set still has to pass all n.
            trial=sorted(selected,key=lambda j:(j not in known,j))
            for n in reversed(samples(1,limit)):
                fn=factorize(n,spf)
                if not any(step_ok(n,j,fn,spf)[0] for j in trial):
                    if n in constraints:
                        raise ArithmeticError("inconsistent constraint")
                    constraints[n]=hits(n,spf)
                    rejected+=1
                    break
            else:
                return dict(limit=limit,minimum=k,order=list(selected),count=len(samples(1,limit)),
                            rejected=rejected,lower=history),sorted(constraints)
    raise ValueError("search limit exceeded")


def initial(limit):
    small=json.loads((HERE/"blocking.json").read_text(encoding="utf8"))
    # Include all observed misses from the two runs and a few short baselines.
    additions=set()
    for filename in ("cover_run","followup"):
        for item in json.loads((HERE/(filename+".json")).read_text(encoding="utf8"))["rounds"]:
            value=item["result"]
            additions.update(value.get("examples",[]))
            additions.update(r["first"] for r in value.get("families",[]) if r["first"])
            if value.get("first"):
                additions.add(value["first"])
    return sorted(set(small)|{n for n in additions if n<=limit})


if __name__=="__main__":
    bound=10_000_000
    answer,block=refine(bound,initial(bound),[4,6,7,8,10,12,15,18,27,30],progress=True)
    print(answer)
    (HERE/"large.json").write_text(json.dumps(dict(result=answer,blocking=block)),encoding="ascii")

