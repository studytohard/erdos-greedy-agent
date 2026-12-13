"""Bounded model-driven research with persistent, replayable observations."""
import argparse
import json
import os
import sqlite3
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from adaptive.research import CoverageAgent, evaluate, get_spf, witness
from llm_agent.llm import LLMClient, LLMConfig, LLMError
from sympy import Rational, factorint

GOAL = "研究 Erdős–Straus 分解。学习短偏移序列，主动寻找反例，再修正序列并在更大区间复验。"
SYSTEM = """你是数论实验规划者。每轮根据最新工具结果选择一个动作。只输出 JSON：
{"plan":"一句可公开的中文研究计划或调整","hypothesis":"一句可检验的中文假设","action":"learn","args":{"limit":20000,"budget":3}}
研究 n=25,49,... 即 n≡1 mod 24；给定 j，x=(n+4j-1)/4，求正整数 y,z 满足 4/n=1/x+1/y+1/z。
工具 learn(limit,budget) 在 n<=limit 上贪心学习偏移序列；test(lo,limit,order) 在 lo<n<=limit 比较指定序列与等长自然序，返回未解和首个反例；inspect(n) 用独立枚举找首个成功 j 和分解；finish() 总结证据和局限，不能声称证明猜想。
limit 在 25..1000000，lo>=0，budget 为 1..8，order 是 1..32 中至多八个不同整数。只使用上述参数。
从短序列开始，依据失败案例修改假设并重新检验，避免重复。至少做两次不同的 test 后才可结束。用简短中文，避免 Markdown。"""
def dump(x):
    return json.dumps(x, ensure_ascii=False)


def integer(x, lo, hi):
    if type(x) is not int or not lo <= x <= hi:
        raise ValueError(f"expected integer {lo}..{hi}")
    return x


def experiment(action, **args):
    if action == "inspect":
        n = integer(args["n"], 25, 1000000)
        if n % 24 != 1:
            raise ValueError("n must be 1 mod 24")
        for j in range(1, 257):
            xyz = witness(n, j, get_spf(n))
            if xyz:
                if sum(Rational(1,x) for x in xyz) != Rational(4,n):
                    raise ArithmeticError("invalid decomposition")
                return dict(n=n, first=j, xyz=xyz, factors=str(factorint(n)), verified=True)
        return dict(n=n, no_solution_through=256)
    limit = integer(args["limit"], 25, 1000000)
    spf = get_spf(limit)
    if action == "learn":
        agent = CoverageAgent(range(25,limit+1,24), range(1,33), spf)
        order = agent.learn(integer(args["budget"],1,8))
        return dict(order=order, remaining=len(agent.pending),
                    gains=[r["gain"] for r in agent.trace])
    if action != "test":
        raise ValueError("unknown tool")
    lo = integer(args["lo"],0,limit-1)
    order = args["order"]
    if not isinstance(order,list) or not 1 <= len(order) <= 8:
        raise ValueError("invalid order")
    if len({integer(j,1,32) for j in order}) != len(order):
        raise ValueError("duplicate offset")
    samples = range(max(25,lo+1+(-lo)%24),limit+1,24)
    if not samples:
        raise ValueError("empty interval")
    rows, a = evaluate(samples,order,spf)
    _, b = evaluate(samples,list(range(1,len(order)+1)),spf)
    return dict(count=len(samples), misses=len(a), baseline=len(b),
                first_miss=min(a,default=None), only_agent=len(b-a),
                only_baseline=len(a-b), remaining=[r["remaining"] for r in rows])


def decide(client, state):
    messages = [{"role":"system","content":SYSTEM},{"role":"user","content":dump(state)}]
    response = client.chat(messages)
    return json.loads(response["content"]), response["model"] or client.config.model


def run(goal=GOAL, steps=8, folder=ROOT/".lab", callback=None, planner=None):
    integer(steps,4,15)
    if planner is None:
        config = LLMConfig.from_env()
        config.model = os.getenv("LLM_MODEL","deepseek-flash")
        config.timeout = 35
        client = LLMClient(config)
        planner = lambda state: decide(client,state)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(folder/"memory.sqlite")
    db.execute("CREATE TABLE IF NOT EXISTS history(id TEXT PRIMARY KEY, goal TEXT, record TEXT)")
    memory = [json.loads(x[0]) for x in db.execute(
        "SELECT record FROM history WHERE goal=? ORDER BY rowid DESC LIMIT 2",(goal,))]
    previous = [dict(id=m["id"],last=[r for r in m["rounds"] if r["action"]=="test"][-1:])
                for m in memory]
    record = dict(id=uuid.uuid4().hex[:10],started=datetime.now(timezone.utc).isoformat(),
                  goal=goal, memory=previous, rounds=[], status="budget")
    out = folder/(record["id"]+".json")
    tests = set()
    for i in range(steps):
        item = dict(action="invalid",args={},plan="",hypothesis="")
        try:
            choice, model = planner(dict(goal=goal,previous=previous,history=record["rounds"],
                                         turns_left=steps-i))
            if not isinstance(choice,dict):
                raise ValueError("expected JSON object")
            for k in ("plan","hypothesis","action"):
                if not isinstance(choice.get(k),str):
                    raise ValueError("invalid "+k)
                item[k] = choice[k][:250]
            action = item["action"]
            args = choice.get("args",{})
            if not isinstance(args,dict):
                raise ValueError("invalid args")
            item.update(model=model,args=args)
            if action=="finish":
                if len(tests)<2:
                    raise ValueError("need two different tests")
                record["status"]="finished"
                result={"tests":len(tests)}
            else:
                result=experiment(action,**args)
                if action=="test":
                    tests.add((args["lo"],args["limit"],tuple(args["order"])))
            item["result"]=result
        except (ValueError,KeyError,TypeError) as exc:
            item["result"]={"error":str(exc)[:160]}
        except LLMError:
            record["status"]="interrupted"
            item["result"]={"error":"DeepSeek request failed"}
            if not record["rounds"]:
                raise
        record["rounds"].append(item)
        out.write_text(dump(record),encoding="utf8")
        db.execute("INSERT OR REPLACE INTO history VALUES (?,?,?)",(record["id"],goal,dump(record)))
        db.commit()
        if callback:
            callback(item)
        if record["status"]!="budget":
            break
    db.close()
    return out


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--goal",default=GOAL)
    parser.add_argument("--steps",default=8,type=int)
    args=parser.parse_args()
    path=run(args.goal,args.steps,callback=lambda x: print(dump(x),flush=True))
    print(path)
    from render import generate
    generate(path)
