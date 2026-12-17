"""Render stored runs locally. A separate reportlab interpreter is optional."""
import json
import os
import subprocess
import sys
from pathlib import Path


def generate(path):
    path = Path(path)
    import importlib.util
    import shutil
    runner=os.getenv("REPORT_PYTHON")
    if runner and not Path(runner).is_file():
        runner=None
    poppler=shutil.which("pdftoppm")
    if not runner and not importlib.util.find_spec("reportlab") and poppler:
        candidate=Path(poppler).parents[4]/"python"/"python.exe"
        if candidate.is_file():
            runner=str(candidate)
    if runner and Path(runner).resolve()!=Path(sys.executable).resolve():
        env = os.environ.copy()
        python = runner; env.pop("REPORT_PYTHON",None)
        subprocess.run([python, str(Path(__file__).resolve()),str(path)],env=env,check=True)
        return path.with_suffix(".pdf")
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    pdfmetrics.registerFont(TTFont("CN",os.getenv("CJK_FONT","C:/Windows/Fonts/simsun.ttc")))
    data=json.loads(path.read_text(encoding="utf8"))
    output=path.with_suffix(".pdf")
    if data.get("mode")=="cover":
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from cover_pdf import create
        return create(data,output)
    c=Canvas(str(output),pagesize=(595,842))
    c.setTitle("数论研究实验记录")
    ink,teal,gray="#162D46","#007368","#496078"
    def text(x,y,s,size=11,color=ink):
        c.setFillColor(color)
        c.setFont("CN",size)
        c.drawString(x,842-y,str(s))
    def wrap(s):
        lines=[]
        for part in str(s).splitlines():
            line=""
            for ch in part:
                if pdfmetrics.stringWidth(line+ch,"CN",11)>497:
                    lines.append(line)
                    line=""
                line+=ch
            lines.append(line)
        return lines
    def page():
        text(44,42,"数论实验室    /    埃尔德什–施特劳斯猜想                          "+data["id"],11,teal)
        text(44,77,"自适应分母搜索研究记录",22)
        text(44,103,data["started"][:19]+" UTC    /    "+str(next((r["model"] for r in data["rounds"] if "model" in r),"未知"))+
             "    /    "+data["status"]+"    /    "+str(len(data["rounds"]))+" 轮",10,gray)
        text(44,801,"有限实验不能证明原猜想。模型假设与工具实测结果分别列示。",10,gray)
        text(524,801,c.getPageNumber(),10,teal)
        return 133
    y=page()
    for line in wrap("研究目标  "+data["goal"])+wrap("考察 n ≡ 1 (mod 24)，n ≥ 25。取 x = (n + 4j - 1)/4，寻找 4/n = 1/x + 1/y + 1/z 的正整数解。顺序基线依次取 j = 1, 2, ...，尝试次数相同。"):
        text(44,y,line)
        y+=17
    y+=14
    if data.get("parent"):
        text(44,y,f'续自 {data["parent"]}，沿用 {data["inherited"]} 轮有效记录。本次失败尝试 {len(data["diagnostics"])} 次。',11,teal)
        y+=25
    valid=[r for r in data["rounds"] if r["action"]=="test" and "count" in r["result"]]
    if valid:
        last=valid[-1]["result"]
        text(44,y,f'末次比较  /  共 {last["count"]:,} 例，智能体漏解 {last["misses"]} 例，顺序搜索漏解 {last["baseline"]} 例。',12,teal)
        y+=26
    audit=path.with_suffix(".audit.json")
    if audit.exists():
        v=json.loads(audit.read_text(encoding="utf8"))
        text(44,y,"外部复核    /    冻结最后一次测试的序列",14,teal)
        y+=24
        summary=(('本次示例中第二轮是训练集复测。' if data['id']=='f70ae30c8d' else '')+f'另在 1,000,000 < n ≤ 1,200,000 的 {v["count"]:,} 例中检验 {v["order"]}，智能体漏解 {v["misses"]} 例，顺序搜索漏解 {v["baseline"]} 例。'
                 f'仅智能体解出 {v["only_agent"]} 例，仅顺序搜索解出 {v["only_baseline"]} 例。此区间已用于其他实验，仅作复核。')
        for line in wrap(summary):
            text(44,y,line)
            y+=17
        y+=18
    for i,r in enumerate(data["rounds"],1):
        a,v=r["args"],r["result"]
        lines=wrap("计划  "+r["plan"])+wrap("假设  "+r["hypothesis"])
        if r["action"]=="invalid":
            lines=["该轮没有执行实验，保留原始错误。"]
        if "error" in v:
            obs=v["error"]
        elif r["action"]=="test":
            obs=f'{a["lo"]} < n ≤ {a["limit"]}，偏移 {a["order"]}。共 {v["count"]} 例，漏解 {v["misses"]} 例，顺序基线漏解 {v["baseline"]} 例。首个未解样本 {v["first_miss"] or "无"}。'
        elif r["action"]=="swap":
            scores="，".join(str(x["remove"])+"→"+str(x["misses"]) for x in v["scores"])
            obs=f'换入 {a["candidate"]} 前漏解 {v["original"]} 例。移除项与替换后漏解数分别为 {scores}。建议 {v["recommended"]}。'
        elif r["action"]=="learn":
            obs=f'训练上限 {a["limit"]}，预算 {a["budget"]}，选出 {v["order"]}，各轮新增 {v["gains"]}，剩余 {v["remaining"]}。'
        elif r["action"]=="inspect" and "xyz" in v:
            obs=f'n = {v["n"]}，首个可行 j = {v["first"]}，分母 {v["xyz"]}。已用有理数等式复核。'
        elif r["action"]=="finish":
            obs=f'共完成 {v["tests"]} 组不同的比较实验。'
        else:
            obs=str(v)
        result=wrap("工具结果  "+obs)
        if y+42+17*(len(lines)+len(result))>780:
            c.showPage()
            y=page()
        text(44,y,f'{i:02}    /    {r["action"]}',14,teal)
        y+=22
        for line in lines:
            text(44,y,line,11,gray)
            y+=17
        for line in result:
            text(44,y,line)
            y+=17
        y+=19
    c.save()
    return output


if __name__=="__main__":
    generate(sys.argv[1])
