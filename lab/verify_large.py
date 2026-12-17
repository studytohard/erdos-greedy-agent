"""Independently check the 10,000,000 result using only divisor pairs.
Usage: python lab/verify_large.py [--csv file.csv]
"""
import argparse
import json
import sys
from math import comb
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from lab.cover import POOL, certify, get_spf, samples, witness


def require(condition, label):
    if not condition:
        raise ArithmeticError(label)


def check_ten(domain):
    require(len(set(domain))==len(domain) and all(n in samples(1,10000000) for n in domain),"invalid blocking rows")
    spf=get_spf(10000000)
    forced=8803369
    require(forced in domain and [j for j in POOL if witness(forced,j,spf)]==[27],"forced offset")
    pool=[j for j in POOL if j!=27]
    need=[n for n in domain if not witness(n,27,spf)]
    columns=[sum(1<<i for i,n in enumerate(need) if not witness(n,j,spf)) for j in pool]
    def visit(first,count,left):
        if not left:
            raise ArithmeticError("unexpected ten-cover on blocking rows")
        if count==1:
            for i in range(first,len(pool)):
                if not (left & columns[i]):
                    raise ArithmeticError("unexpected ten-cover on blocking rows")
            return len(pool)-first
        size=0
        for i in range(first,len(pool)-count+1):
            size+=visit(i+1,count-1,left & columns[i])
        return size
    total=visit(0,9,(1<<len(need))-1)
    require(total==comb(31,9),"subset count")
    return dict(forced=27,blocking=len(domain),after_forced=len(need),examined=total,ten_covers=0)


def verify(path=None):
    data=json.loads((HERE/"large.json").read_text(encoding="utf8"))
    result=data["result"]
    require(result["minimum"]==len(result["order"])==11 and result["limit"]==10000000,"claim")
    check=check_ten(data["blocking"])
    print("Lower bound",check,flush=True)
    if path:
        with Path(path).open("x",newline="",encoding="ascii") as fp:
            upper=certify(result["order"],10000000,fp)
    else:
        upper=certify(result["order"],10000000)
    require(upper["uncovered"]==0 and upper["verified"]==416666,"upper bound")
    print("Upper bound",upper,flush=True)
    return {**check,**upper,"minimum":11,"order":result["order"]}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--csv")
    parser.add_argument("--output")
    args=parser.parse_args()
    result=verify(args.csv)
    if args.output:
        Path(args.output).write_text(json.dumps(result,indent=2),encoding="utf8")

