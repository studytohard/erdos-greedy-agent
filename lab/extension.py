import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
from lab.cover import execute, get_spf, samples, witness
HERE=Path(__file__).resolve().parent
if __name__=="__main__":
    order=json.loads((HERE/"large_check.json").read_text())["order"]
    extra=execute("challenge",order=order,lo=10000000,limit=12000000)
    spf=get_spf(12000000)
    fail=[n for n in samples(10000000,12000000) if not any(witness(n,j,spf) for j in order)]
    if len(fail)!=extra["uncovered"] or fail[:6]!=extra["examples"]:
        raise ArithmeticError("unexpected mismatches")
    repaired=[dict(n=n,j=2,xyz=witness(n,2,spf)) for n in fail]
    if any(not item["xyz"] for item in repaired):
        raise ArithmeticError("offset 2 fails")
    only27=execute("challenge",order=[4,6,7,8,10,12,15,18,27,30],lo=8000000,limit=10000000)
    v=dict(order=order,lo=10000000,limit=12000000,extra=extra,misses=fail,repairs=repaired,plus27=only27)
    print(v)
    (HERE/"extension.json").write_text(json.dumps(v,indent=2),encoding='utf8')
