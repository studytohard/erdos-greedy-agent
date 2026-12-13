"""Render the fixed study from results.json, with checked narrative anchors."""
from pathlib import Path
import json
import os
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

root = Path(__file__).resolve().parent
data = json.loads((root/"results.json").read_text(encoding="utf8"))
T, A, B = (data[k] for k in ("trace", "learned", "baseline"))
a, b = set(data["agent_misses"]), set(data["baseline_misses"])
assert [r["chosen"] for r in T] == [6,2,3,8,30,10,7]
assert (len(a-b),len(b-a),len(a&b)) == (8,27,6)
assert all(data["rescue"].values()) and data["audit"] == 10688
pdfmetrics.registerFont(TTFont("cn",os.getenv("CJK_FONT","C:/Windows/Fonts/simsun.ttc")))
c = canvas.Canvas(str(root/"report.pdf"),pagesize=(595,842),invariant=1)
c.setTitle("自适应分母搜索 | Erdős–Straus 实验")
ink, teal, rust, gray = "#122B42","#00796E","#B84C26","#475F71"
def label(x,y,s,size=11,color=ink,font="cn"):
    c.setFont(font,size)
    c.setFillColor(color)
    c.drawString(x,842-y,str(s))
def rect(x,y,w,h,col):
    c.setFillColor(col)
    c.rect(x,842-y-h,w,h,fill=1,stroke=0)
def lines(y,*ss):
    for i,s in enumerate(ss):
        assert pdfmetrics.stringWidth(s,"cn",11)<508,s
        label(44,y+19*i,s)
def page(n,title):
    label(44,42,"EXPERIMENTAL MATHEMATICS    /    ERDOS–STRAUS",10,teal,"Helvetica-Bold")
    label(507,42,f"0{n} / 02",10,gray,"Helvetica")
    rect(44,54,507,1,teal)
    label(44,95,title,24)
    rect(44,792,507,1,"#CFDEDF")
    label(44,811,"studytohard  /  erdos-greedy-agent                                     adaptive  /  results.json",10,gray,"Helvetica")
def heading(y,s):
    label(44,y,s,15,teal)
page(1,"七次尝试，怎样选择第一个分母？")
lines(128,"埃尔德什–施特劳斯猜想问：对每个整数 n ≥ 2，是否存在正整数 x、y、z，使得")
label(155,170,"4 / n  =  1 / x  +  1 / y  +  1 / z",20,teal,"Times-Bold")
lines(202,"我们只考察 n ≡ 1 (mod 24) 且 n ≥ 25 的整数，包含合数。设 x = (n + 4j - 1) / 4。",
      "顺序搜索从 j = 1 开始逐个尝试。若先从小样本学习偏移顺序，同等次数下能多解多少例？")
rect(44,244,507,92,"#EAF4F2")
for x,num,s in [(60,len(b),"顺序搜索漏解"),(230,len(a),"智能体漏解"),(392,len(b)-len(a),"净增分解数")]:
    label(x,286,num,28,teal,"Helvetica-Bold")
    label(x,314,s,12)
heading(375,"测试集上的逐轮比较")
lines(401,"训练取 n ≤ 200,000，共 8,333 例。冻结策略后，测试取 200,000 < n ≤ 1,000,000，",
      "共 33,333 例。下图为每轮结束后仍未找到分解的样本数，纵轴采用对数刻度。")
from math import log10
for v in (10,100,1000,10000):
    y=660-62*(log10(v)-1)
    rect(99,y,436,.6,"#DBE5E8")
    label(49,y+4,v,10,gray,"Helvetica")
for rows,col,dy in [(A,teal,15),(B,rust,-9)]:
    pts=[(112+68*i,660-62*(log10(r["remaining"])-1)) for i,r in enumerate(rows)]
    c.setStrokeColor(col)
    c.setLineWidth(2)
    for p,q in zip(pts,pts[1:]):
        c.line(p[0],842-p[1],q[0],842-q[1])
    for i,(x,y) in enumerate(pts):
        c.setFillColor(col)
        c.circle(x,842-y,3,stroke=0,fill=1)
        label(x-8,y+dy,rows[i]["remaining"],10,col,"Helvetica-Bold")
        label(x-4,694,i+1,10,gray,"Helvetica")
label(46,694,"轮次",10,gray)
label(320,453,"顺序搜索",11,rust)
label(425,453,"自适应搜索",11,teal)
calls=lambda rows:data["test"]+sum(r["remaining"] for r in rows[:-1])
lines(735,f"找到分解即停止。智能体共调用判定器 {calls(A):,} 次，顺序搜索调用 {calls(B):,} 次，减少约 12.4%。",
      "该统计不含训练开销。不同偏移的判定成本不同，因此不能据此断言实际耗时更短。")
c.showPage()
page(2,"从剩余样本到下一轮决策")
lines(128,"智能体保存未解训练集，每轮对 1 至 32 中尚未使用的偏移逐一计分，每解一例得一分。",
      "选择得分最高者，同分取较小值，移除已解样本后重新评分。覆盖全部样本、无增益、",
      "候选耗尽或达到八轮时停止。本次第七轮提前结束，测试阶段沿用这七个偏移。")
cols=[53,116,194,274,371,464]
rect(44,189,507,28,ink)
for x,s in zip(cols,["轮次","选择 j","新增分解","次选 j / 得分","训练剩余","测试新增"]):
    label(x,208,s,10,"#FFFFFF")
for i,r in enumerate(T):
    y=236+24*i
    if i%2==0:rect(44,y-16,507,24,"#EDF5F5")
    j,g=sorted(r["scores"].items(),key=lambda t:(-t[1],int(t[0])))[1]
    for x,s in zip(cols,[i+1,r["chosen"],r["gain"],f"{j} / {g}",r["remaining"],A[i]["gain"]]):
        label(x,y,s,11,ink,"Helvetica")
lines(416,"首轮 j = 6 比 j = 2 多覆盖 101 例。第二轮只看余下的 853 例，j = 2 仍能补上 691 例。",
      "末轮只剩一例，j = 7 与 15 同分。训练集全部覆盖，测试集仍漏掉 14 例。")
heading(471,"如何核验分解")
lines(497,"将 4/n - 1/x 约为 p/q，则 (py - q)(pz - q) = q²。取正约数 d | q² 且 d ≡ -q (mod p)，",
      "得到 y = (q + d)/p、z = (q + q²/d)/p。因 p、q 互素，互补约数也满足同一同余式。",
      "主程序用素因子幂的余数集合判定；复核程序枚举 d ≤ q 并将解代回原式。每隔 100 个",
      "测试样本取一例，逐个检查 32 个偏移，10,688 次判定一致。两种算法共用因数分解函数。")
heading(598,"两种顺序各自漏掉了什么？")
lines(624,"智能体独自解出 27 例，例如 n = 219409，取 j = 8 得到下列可直接代入的分解。")
label(67,652,"4 / 219409  =  1 / 54860  +  1 / 388301823  +  1 / 8075536936740",15,teal,"Times-Bold")
lines(681,"顺序搜索独自解出 8 例，例如 n = 358801 在 j = 1 即成功。双方都漏掉 6 例。另行按",
      "自然顺序复查并集中的 41 例，最迟在 j = 15 找到解。补查不计入前页成绩。",
      "有限区间的比较不能证明原猜想或全局最优性。下一步可在更大区间检验末轮并列的影响。")
label(44,763,"相关研究   B. Dahan (2026), Sieve dimension and search depth for the Erdos–Straus conjecture.",9,gray)
label(44,778,"https://arxiv.org/abs/2608.24035     本文的单偏移预算与该预印本的双参数深度定义不同。",9,gray)
c.linkURL("https://arxiv.org/abs/2608.24035",(44,60,200,85))
c.save()
