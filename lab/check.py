"""Replay numerical observations, then evaluate the final order above the planner's ceiling."""
import json
import sys
from pathlib import Path
from agent import experiment, evaluate, get_spf, cover


def audit(path):
    data=json.loads(path.read_text(encoding="utf8"))
    calc=cover.execute if data.get("mode")=="cover" else experiment
    order=None
    checked=0
    for item in data["rounds"]:
        if "error" in item["result"] or item["action"]=="finish":
            continue
        if calc(item["action"],**item["args"])!=item["result"]:
            raise ValueError("Observation mismatch")
        checked+=1
        if item["action"]=="test":
            order=item["args"]["order"]
    if data.get("mode")=="cover":
        return dict(checked=checked)
    if not order:
        raise ValueError("No tested strategy")
    samples=range(1000009,1200001,24)
    assert samples[0]%24==1 and samples[0]-24<=1000000
    spf=get_spf(1200000)
    _,a=evaluate(samples,order,spf)
    _,b=evaluate(samples,list(range(1,len(order)+1)),spf)
    result=dict(checked=checked,order=order,count=len(samples),misses=len(a),
                baseline=len(b),only_agent=len(b-a),only_baseline=len(a-b),both_missed=len(a&b))
    path.with_suffix(".audit.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    return result


if __name__=="__main__":
    print(audit(Path(sys.argv[1])))
