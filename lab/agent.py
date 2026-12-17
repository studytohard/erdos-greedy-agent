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
from lab import cover

GOAL = "研究 Erdős–Straus 分解。学习短偏移序列，主动寻找反例，再修正序列并在更大区间复验。"
SYSTEM = """你是数论实验规划者。每轮根据最新工具结果选择一个动作。只输出 JSON：
{"plan":"一句可公开的中文研究计划或调整","hypothesis":"一句可检验的中文假设","action":"learn","args":{"limit":20000,"budget":3}}
研究 n=25,49,... 即 n≡1 mod 24；给定 j，x=(n+4j-1)/4，求正整数 y,z 满足 4/n=1/x+1/y+1/z。
工具 learn(limit,budget) 在 n<=limit 上贪心学习偏移序列；test(lo,limit,order) 在 lo<n<=limit 比较指定序列与等长自然序，返回未解和首个反例；inspect(n) 用独立枚举找首个成功 j 和分解；finish() 总结证据和局限，不能声称证明猜想。
limit 在 25..1000000，lo>=0，budget 为 1..8，order 是 1..32 中至多八个不同整数。只使用上述参数。
当已有8项且inspect找到新偏移时，优先调用 swap(lo,limit,order,candidate) 枚举所有单项替换。随后用test验证推荐序列，再总结。若只剩一轮且已有两次test，选finish。correction非空时按反馈纠错。每次返回单个完整JSON对象。
从短序列开始，依据失败案例修改假设并重新检验，避免重复。至少做两次不同的 test 后才可结束。用简短中文，避免 Markdown。"""
COVER_GOAL = ("研究固定偏移量集合的最小覆盖。在百万以内确定最小项数，并检验最优集合的同余规律能否推广。"
              "找出原项数首次不足的界点，尝试覆盖至五百万，再用更大区间找反例，提出可检验的新猜想。")
COVER_SYSTEM = """你是埃尔德什–施特劳斯猜想的数论实验规划者。每次只返回一个 JSON 对象，
字段为 plan（下一步公开实验计划）、hypothesis（可检验的数学假设）、action、args（对象）。中文简短，不输出思维过程。
样本 25≤n≤N，n≡1 mod 24，x=(n-1)/4+j，所有样本使用同一组 j∈{1,...,32}。
能对某个候选x求出正整数y,z使4/n=1/x+1/y+1/z即覆盖。以下为全部工具，自行选择参数和顺序，不能重复同一实验。
optimize(limit) 给出所有最小覆盖的数量、交集和前八组，并穷举少一项时的最少未解数。limit 是10万至100万的10万倍数。
pattern(limit,mod,residue,minimum) 检验该上限下每个最小集合是否至少有minimum个偏移j模mod余residue。
请根据观察自己提出有信息量的同余规律，先检验百万再换一个上限找反例，2≤mod≤32，0≤residue<mod，1≤minimum≤8。
frontier(end) 枚举所有百万最小集合在扩展区间的首次漏解和可补全的单项 single_additions，1000000<end≤5000000。
certify(order,limit) 对指定整数列表逐例用约数与整数等式验算，25≤limit≤10000000，至多16个偏移。选择能覆盖五百万的集合复核。
challenge(order,lo,limit) 仅测 lo<n≤limit，1000000≤lo<limit≤12000000。扩展检验前固定列表，不能在同一段反复挑选。
synthesize() 用已保存的必要约束重新求解千万上限的最小项数与一组覆盖，并全量检验。若已有800万以上的反例，先检验prior_claim的具体集合，再尝试这个工具，比较同样长度的不同构造。
inspect(n) 对单个样本用独立的正约数枚举列出1到32中所有可行偏移并给出示例。
如有 prior_claim，先用challenge在猜想指定区间复验该具体集合，检查漏解原因。若尚有轮次，检验模3规律在50万上限能否保持。结尾提出一条更精确、可证伪且未验证的数学猜想。
finish() 的plan陈述实测结论，hypothesis给出一个尚待验证的具体数学猜想。不得把未解当作原猜想反例。
关注turns_left，避免无效重复。校验错误参考correction。大整数不用千位逗号。"""
def dump(x):
    return json.dumps(x, ensure_ascii=False)


def integer(x, lo, hi):
    if type(x) is not int or not lo <= x <= hi:
        raise ValueError(f"expected integer {lo}..{hi}")
    return x


def experiment(action, **args):
    if action in cover.SCHEMA and action!="inspect":
        return cover.execute(action,**args)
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
    if action not in ("test","swap"):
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
    if action=="swap":
        candidate=integer(args["candidate"],1,32)
        if candidate in order:
            raise ValueError("candidate already present")
        _,original=evaluate(samples,order,spf)
        scores=[]
        for j in order:
            trial=[candidate if x==j else x for x in order]
            _,missed=evaluate(samples,trial,spf)
            scores.append(dict(remove=j,misses=len(missed),fixed=len(original-missed),
                               lost=len(missed-original)))
        best=min(scores,key=lambda r:(r["misses"],r["lost"],r["remove"]))
        proposed=[candidate if x==best["remove"] else x for x in order]
        return dict(original=len(original),scores=scores,
                    recommended=proposed if best["misses"]<=len(original) else order)
    rows, a = evaluate(samples,order,spf)
    _, b = evaluate(samples,list(range(1,len(order)+1)),spf)
    return dict(count=len(samples), misses=len(a), baseline=len(b),
                first_miss=min(a,default=None), only_agent=len(b-a),
                only_baseline=len(a-b), remaining=[r["remaining"] for r in rows])


def parse_reply(raw):
    if not isinstance(raw,str) or not raw.strip():
        raise ValueError("empty response")
    text=raw.strip().lstrip("\ufeff")
    start=text.find("{")
    if start<0:
        raise ValueError("no JSON object")
    obj,end=json.JSONDecoder().raw_decode(text,start)
    if "{" in text[end:] or text[:start].strip().startswith("["):
        raise ValueError("ambiguous JSON")
    return obj


def decide(client,state,system=SYSTEM):
    messages=[{"role":"system","content":system},{"role":"user","content":dump(state)}]
    reply=client.chat(messages)
    return parse_reply(reply["content"]),reply["model"] or client.config.model


def fingerprint(action,args):
    return json.dumps([action,args],sort_keys=True)


def run(goal=GOAL,steps=8,folder=ROOT/".lab",callback=None,planner=None,resume=None,mode="classic"):
    """Steps count valid decisions. Resume copies valid evidence into a new file."""
    integer(steps,1,15)
    old=json.loads(Path(resume).read_text(encoding="utf8")) if resume else {}
    mode=old.get("mode","classic") if resume else mode
    if mode not in ("classic","cover"):
        raise ValueError("bad mode")
    if mode=="cover" and goal==GOAL:
        goal=COVER_GOAL
    if planner is None:
        config=LLMConfig.from_env()
        config.model=os.getenv("LLM_MODEL","deepseek-flash")
        config.timeout=45
        client=LLMClient(config)
        planner=lambda state: decide(client,state,COVER_SYSTEM if mode=="cover" else SYSTEM)
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    goal=old.get("goal",goal)
    claim=next((r["hypothesis"] for r in reversed(old.get("rounds",[]))
                if r["action"]=="finish" and "error" not in r["result"]),None)
    history=[r for r in old.get("rounds",[]) if "error" not in r["result"]
             and r["action"] not in ("invalid","finish")]
    db=sqlite3.connect(folder/"memory.sqlite")
    db.execute("CREATE TABLE IF NOT EXISTS history(id TEXT PRIMARY KEY, goal TEXT, record TEXT)")
    previous=[]
    for (raw,) in db.execute("SELECT record FROM history WHERE goal=? ORDER BY rowid DESC LIMIT 2",(goal,)):
        m=json.loads(raw)
        previous.append(dict(id=m["id"],last=[r for r in m["rounds"]
            if r["action"] in ("test","challenge","certify") and "error" not in r["result"]][-1:]))
    record=dict(id=uuid.uuid4().hex[:10],started=datetime.now(timezone.utc).isoformat(),
        goal=goal,mode=mode,memory=previous,rounds=history,status="running",diagnostics=[],
        parent=old.get("id"),prior_claim=claim,inherited=len(history),budget=steps)
    out=folder/(record["id"]+".json")
    def save():
        tmp=out.with_suffix(".tmp")
        tmp.write_text(dump(record),encoding="utf8")
        tmp.replace(out)
        with db:
            db.execute("INSERT OR REPLACE INTO history VALUES (?,?,?)",(record["id"],goal,dump(record)))
    seen={fingerprint(r["action"],r["args"]) for r in history}
    tests=sum(r["action"]=="test" for r in history)
    schema={"inspect":{"n"},"learn":{"limit","budget"},"test":{"lo","limit","order"},
            "swap":{"lo","limit","order","candidate"},"finish":set()}
    if mode=="cover":
        schema={**cover.SCHEMA,"finish":set()}
    try:
        for i in range(steps):
            feedback=""
            for attempt in range(3):
                try:
                    choice,model=planner(dict(goal=goal,prior_claim=claim,previous=previous,history=history,
                        turns_left=steps-i,correction=feedback))
                    if not isinstance(choice,dict) or not all(isinstance(choice.get(k),str)
                            and choice[k].strip() for k in ("plan","hypothesis","action")):
                        raise ValueError("missing plan, hypothesis or action")
                    action=choice["action"]
                    args=choice.get("args",{})
                    if action not in schema or not isinstance(args,dict) or set(args)!=schema[action]:
                        raise ValueError("invalid action or argument names")
                    key=fingerprint(action,args)
                    if key in seen:
                        raise ValueError("duplicate experiment; change parameters or finish")
                    if mode=="cover" and action=="finish":
                        actions={r["action"] for r in history}
                        if "optimize" not in actions or len(history)<2:
                            raise ValueError("first run optimize and another experiment")
                        result={"experiments":len(history)}
                        record["status"]="finished"
                    elif action=="finish":
                        if tests<2:
                            raise ValueError("need two different tests")
                        result={"tests":tests}
                        record["status"]="finished"
                    else:
                        result=cover.execute(action,**args) if mode=="cover" else experiment(action,**args)
                    item=dict(action=action,args=args,result=result,model=model,
                        plan=choice["plan"][:250],hypothesis=choice["hypothesis"][:250])
                    history.append(item)
                    seen.add(key)
                    tests+=int(action=="test")
                    break
                except (ValueError,TypeError,KeyError,LLMError) as exc:
                    feedback="DeepSeek request failed" if isinstance(exc,LLMError) else str(exc)[:140]
                    record["diagnostics"].append(dict(turn=len(history)+1,attempt=attempt+1,error=feedback))
                    save()
                    if isinstance(exc,LLMError) or len(record["diagnostics"])>=5 or attempt==2:
                        record["status"]="interrupted"
                        save()
                        if not history and isinstance(exc,LLMError):
                            raise
                        return out
            if i==steps-1 and record["status"]=="running":
                record["status"]="budget"
            save()
            if callback:
                callback(item)
            if record["status"]=="finished":
                break
        return out
    finally:
        db.close()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--goal",default=GOAL)
    parser.add_argument("--steps",default=8,type=int)
    parser.add_argument("--mode",choices=("classic","cover"),default="classic")
    parser.add_argument("--resume",type=Path)
    args=parser.parse_args()
    path=run(args.goal,args.steps,mode=args.mode,resume=args.resume,callback=lambda x: print(dump(x),flush=True))
    print(path)
    from render import generate
    generate(path)
