"""ReportLab renderer for the set-cover experiments. CN is registered by render.py."""
import json
import os
import re
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

HERE=Path(__file__).resolve().parent
INK="#142D45"
BLUE="#124F83"
RED="#973D28"
GRAY="#455B70"
def summary(r):
    a,v=r["args"],r["result"]
    action=r["action"]
    if action=="optimize":
        return f'上限 {a["limit"]:,}，最少 {v["minimum"]} 项，共 {v["number"]} 组。少一项至少漏 {v["lower"]["min_misses"]} 例。'
    if action=="pattern":
        return f'上限 {a["limit"]:,}，检验每组至少 {a["minimum"]} 项模 {a["mod"]} 余 {a["residue"]}，{v["passing"]}/{v["total"]} 组符合。'
    if action=="frontier":
        return f'检验至 {a["end"]:,}，八项覆盖首次不足的上限为 {v["first_impossible"] or "本次未见"}。'
    if action=="certify":
        return f'{a["order"]} 核验通过 {v["verified"]:,} 例，漏解 {v["uncovered"]} 例。'
    if action=="challenge":
        return f'{a["lo"]:,} < n ≤ {a["limit"]:,}，{v["count"]:,} 例中漏掉 {v["uncovered"]} 例，首例为 {v["first"] or "无"}。'
    if action=="inspect":
        return f'n = {a["n"]:,} 的可行偏移为 {v["valid_offsets"]}。'
    if action=="synthesize":
        return f'最少 {v["minimum"]} 项，{v["order"]} 覆盖 {v["count"]:,} 例。'
    return f'模型结束研究，累计 {v["experiments"]} 次计算。'


def create(data,output):
    c=Canvas(str(output),pagesize=(595,842))
    c.setTitle("埃尔德什–施特劳斯猜想的固定偏移最小覆盖")
    strong="CN"
    if Path("C:/Windows/Fonts/simhei.ttf").exists():
        pdfmetrics.registerFont(TTFont("Hei","C:/Windows/Fonts/simhei.ttf"))
        strong="Hei"
    def text(x,y,s,size=11.5,color=INK,font="CN",center=False):
        c.setFillColor(color); c.setFont(font,size)
        (c.drawCentredString if center else c.drawString)(x,842-y,str(s))
    def line(y):
        c.setStrokeColor("#B5C8D7"); c.line(45,842-y,550,842-y)
    def wrap(s):
        out=[]
        row=""
        for word in re.findall(r'[0-9][0-9,]*|.',str(s)):
            if pdfmetrics.stringWidth(row+word,"CN",11.5)>492 and word not in '，。？！、）':
                out.append(row)
                row=""
            row+=word
        return out+[row]
    def para(y,s,color=INK):
        for row in wrap(s):
            text(45,y,row,color=color)
            y+=19
        return y+9
    def head(y,s):
        text(45,y,s,15,BLUE,strong)
        return y+25
    def page(title):
        text(45,42,"人工智能与数学    /    实验数论",11,BLUE,strong)
        text(407,42,"研究日期    "+data["started"][:10],10,GRAY)
        line(55)
        text(45,96,title,21,INK,strong)
        line(790)
        text(45,810,"Erdos-Greedy-Agent      /      "+data["id"],9,GRAY)
        text(532,810,c.getPageNumber(),10,BLUE,strong)
        return 133
    def table(y,xs,items):
        for i,row in enumerate(items):
            if i%2==0 or i==0:
                c.setFillColor(BLUE if not i else "#EAF2F8")
                c.rect(45,842-y-27,505,27,stroke=0,fill=1)
            for x,w in zip(xs,row):
                text(x,y+18,w,10.5,"#FFFFFF" if not i else INK,strong if not i else "CN",True)
            y+=27
        line(y)
        return y+26
    rounds=data["rounds"]
    if data["id"]=="5e1b687553":
        proof=json.loads((HERE/"large_check.json").read_text())
        extension=json.loads((HERE/"extension.json").read_text())
        bounds=json.loads((HERE/"thresholds.json").read_text(encoding="utf8"))
        if [(r["first_impossible"],r["combinations"],r["upper"]["uncovered"]) for r in bounds]!=[(8173201,28048800,0),(9504889,64512240,0)]:
            raise ValueError("threshold verification mismatch")
        if proof["order"]!=rounds[14]["result"]["order"] or extension["misses"]!=[10592521]:
            raise ValueError("report data mismatch")
        y=page("埃尔德什–施特劳斯猜想的固定偏移最小覆盖")
        y=para(y,"同一组偏移量能为多少个整数找到单位分数分解？当候选偏移限定为 1 至 32，所有样本共用一组偏移时，百万以内最少要选 8 项，千万以内最少要选 11 项。")
        y=head(y+5,"一、从单位分数到集合覆盖")
        y=para(y,"原猜想问，对每个整数 n ≥ 2，是否总有正整数 x、y、z 使下式成立？")
        text(297,y+3,"4/n = 1/x + 1/y + 1/z",19,BLUE,"Times-Italic",True)
        y=para(y+35,"实验只取 25 ≤ n ≤ N 且 n ≡ 1 (mod 24) 的数。写成 n = 4k + 1，取 x = k + j，偏移量 j 在 1 到 32 中选。把 4/n - 1/x 约成最简分数 p/q。通分并配成乘积，得到")
        text(297,y+2,"(py - q)(pz - q) = q²",17,BLUE,"Times-Italic",True)
        y=para(y+32,"若 q² 有正因子 d 满足 d ≡ -q (mod p)，因 p 与 q 互素，配对因子 q²/d 也满足同一条件。因此 y = (q+d)/p、z = (q+q²/d)/p 都是正整数。反向由上式也可得到这样的因子。")
        y=para(y,"记 A(n) 为能解出样本 n 的所有候选偏移量。要找的最小值 m(N) 是集合 S 的最少项数，使每个 A(n) 至少包含 S 中的一项。只要有一项成功即可，集合内部的顺序不会改变覆盖范围。")
        y=head(y+4,"二、为什么千万以内恰好需要十一项")
        y=para(y,"下界取自 504 个样本。在候选池内，8,803,369 只有偏移量 27 可行，任何覆盖都必须包含它。选入 27 后还有 459 个约束样本。穷举从其余 31 项选 9 项的 20,160,075 种组合，全部至少漏掉一个样本。更短的集合也不可能成功，否则补齐到十项即可。")
        y=para(y,"上界由下面这组固定偏移给出。程序为 416,666 个样本逐一构造了正整数分母，并逐例验证 4xyz = n(xy+xz+yz)，全部通过。",INK)
        text(297,y+3,"S = {1, 4, 6, 7, 8, 10, 12, 15, 18, 27, 30}",16,RED,"Times-Bold",True)
        y=para(y+32,"所以 m(10,000,000) = 11。这个有限结论不要求该集合唯一，也不涉及允许任意偏移时的最优性。",BLUE)
        if y>807: raise ValueError(("page 1",y))
        c.showPage()
        y=page("偏移集合在什么位置失效？")
        y=head(y,"三、最小项数在哪些位置增加")
        y=para(y,"百万以内共有 41,666 个指定样本。穷举 3,365,856 种七项组合，最少仍漏 3 例。恰好有四组八项集合能覆盖全部样本。")
        rows=[["八项集合","首个未解数","至五百万漏解数"]]
        for f in rounds[3]["result"]["families"]:
            rows.append([", ".join(map(str,f["order"])),f'{f["first"]:,}',f["misses"]])
        y=table(y,[166,348,484],rows)
        y=para(y,"任何覆盖更大区间的八项集合都在表中。取四个首个未解数的最大值，可知八项从 1,911,121 起必定不够。")
        y=para(y,"在第二组中依次添入 7、27、1，得到下表各段的覆盖。另用程序在 8,173,201 处穷举 28,048,800 种九项组合，在 9,504,889 处穷举 64,512,240 种十项组合，均无解。两次下界检验只需 491 和 513 个样本。上界逐例核验。")
        y=table(y,[211,460],[["样本上限 N 的已验证范围","最小项数 m(N)"],["1,000,000 ≤ N ≤ 1,911,120","8"],["1,911,121 ≤ N ≤ 8,173,200","9"],["8,173,201 ≤ N ≤ 9,504,888","10"],["9,504,889 ≤ N ≤ 10,592,520","11"]])
        y=head(y+2,"四、如何看待模型提出的规律")
        y=para(y,"模型猜测每组最小覆盖至少含三个 3 的倍数。100 万时 4 组、80 万时 22 组全部符合，50 万时 131 组中有 6 组例外，如 {1,3,4,6,8,10,16,26}。")
        y=para(y,"冻结十一项集合后，另查千万至一千二百万的 83,333 个样本，仅 10,592,521 未解。这个数可由偏移量 2 解出。这里推翻的是固定集合的外推猜想。",RED)
        if y>807: raise ValueError(("page 2",y))
        c.showPage()
        y=page("智能体如何修正假设")
        y=para(y,"DeepSeek Flash 根据计算结果选择实验。Python 用集合交集和分支搜索求解，复核程序另行枚举正因子。三次运行合并后保留 15 次工具计算和末次总结。下表按问题归纳操作，原始计划与假设见配套记录。")
        for label,s in [
            ("第 1 至 3 步    确定最小项数并检验同余规律","模型选择百万上限求解，得到 4 组八项集合，交集是 {4,6,10,15,18}。其中 6、15、18 都是 3 的倍数，模型由此提出假设，再把上限改到 80 万检验。"),
            ("第 4 至 7 步    检查哪一组能够延伸","第一组加入 2 后，仍漏掉 3,193,369。模型随后选择第二组并加入 7，逐例验算五百万内共 208,333 个样本，再检查五百万至八百万的 125,000 个样本，两次均未漏解。"),
            ("第 8 至 11 步    检验九项集合的外推猜想","扩大到千万后，9 项集合漏掉 8,173,201、8,803,369、9,504,889 和 9,987,961。枚举前三个样本的可行偏移后，模型发现 8,803,369 必须使用 27，而 9,504,889 不能用 27。"),
            ("第 12 至 14 步    同时检验两条假设","模型加上 14 和 27 后，仍漏掉 9,987,961。单独检查发现偏移量 1 可解。随后它在 50 万上限找到了同余假设的反例。原始总结中提到只加 27 就剩一例，复算表明只加 27 还剩两例。"),
            ("第 15 至 16 步    重新求解并给出待验猜想","程序此前从 427 条约束出发，每次把失败样本加入约束，最终得到 504 条。模型调用优化工具，用这些约束重新求解并全量检查。解中用 1 替换了 14。模型最后提出的区间外推由报告整理时另行测试，结果见第 2 页。")]:
            y=head(y+3,label)
            y=para(y,s)
        y=para(y+2,"原始运行编号为 ab78effd99、4b5acb741e、5e1b687553。首轮运行另有三次格式错误，程序重试后恢复，未计入计算步骤。",GRAY)
        text(45,y+2,"github.com/studytohard/erdos-greedy-agent/tree/main/lab",10,BLUE,"Helvetica")
        if y>780: raise ValueError(("page 3",y))
    else:
        y=page("固定偏移最小覆盖实验记录")
        y=para(y,data["goal"])
        y=para(y,"范围为 n ≥ 25 且 n ≡ 1 (mod 24)，偏移量在 1 到 32 中选。以下假设由模型提出，须与计算结果区分。")
        for i,r in enumerate(rounds,1):
            statement=r["hypothesis"]
            obs=summary(r)
            if y+70+19*(len(wrap(statement))+len(wrap(obs)))>775:
                c.showPage()
                y=page("实验记录（续）")
            y=head(y+3,f'第 {i} 步    {r["action"]}')
            y=para(y,statement,GRAY)
            y=para(y,obs)
        if not rounds: para(y,"尚无有效实验，请检查诊断记录。")
    c.save()
    return output

