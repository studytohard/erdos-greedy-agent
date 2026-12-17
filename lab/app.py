import json
import sys
from pathlib import Path
import streamlit as st

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from agent import GOAL, COVER_GOAL, ROOT, run, LLMError
from render import generate
from check import audit

st.set_page_config(page_title="数论研究室",layout="wide")
st.title("数论研究室 · Erdős–Straus")
st.latex(r"\frac4n=\frac1x+\frac1y+\frac1z,\quad x=\frac{n+4j-1}{4}")
st.caption("研究范围为 n ≥ 25 且 n ≡ 1 (mod 24)。未找到分解只意味着当前偏移序列未覆盖该样本。")
files=sorted((ROOT/".lab").glob("*.json"),key=lambda p:-p.stat().st_mtime)
choices={"最小覆盖研究（完整实验）":HERE/"minimum.json",
         "第一阶段（寻找临界点）":HERE/"cover_run.json",
         "第二阶段（检验九项猜想）":HERE/"followup.json"}
choices.update({p.stem:p for p in files if len(p.stem)==10 and all(c in "0123456789abcdef" for c in p.stem)})
choices["续跑示例 · 9 轮"]=HERE/"resumed.json"
choices["已完成的 DeepSeek 示例"]=HERE/"example.json"
with st.sidebar:
    st.header("研究设置")
    mode="cover" if st.radio("实验类型",["最小覆盖","原版偏移搜索"] )=="最小覆盖" else "classic"
    goal=st.text_area("研究目标",COVER_GOAL if mode=="cover" else GOAL,height=150,max_chars=300,key="goal_"+mode)
    if mode=="cover":
        st.caption("模型可选择组合优化、同余检验、临界点搜索、逐例核验和千万范围求解。首次计算需数分钟。")
    steps=st.slider("本次新增有效轮数",1,15,8)
    st.caption("实时运行会向 DeepSeek 发送目标、同目标历史摘要及工具结果，产生 API 用量。回放免费。")
    start=st.button("开始实时研究",type="primary",disabled=not goal.strip())
    if "pending_run" in st.session_state:
        st.session_state["history_id"]=st.session_state.pop("pending_run")
    selected=st.selectbox("回放记录",list(choices),key="history_id")
    resume=st.button("从选中记录继续研究")
    st.caption("续跑沿用原目标与有效实验，另存为新记录。解析失败最多重试两次，可能增加用量。")
path=choices[selected]
if start or resume:
    with st.status("正在调用 DeepSeek",expanded=True) as status:
        try:
            path=run(goal,steps,mode=mode,resume=path if resume else None,callback=lambda r: st.write(r["action"],r["plan"],r["result"]))
        except LLMError:
            st.error("模型调用失败，请检查密钥、余额、模型名和网络。未切换到模拟模式。")
            st.stop()
        status.update(label="本次运行已保存",state="complete")
    st.session_state["pending_run"]=path.stem
    st.rerun()
else:
    st.info("正在回放历史记录 · "+selected)
data=json.loads(path.read_text(encoding="utf8"))
st.subheader(data["goal"])
if data.get("mode")=="cover":
    st.caption("所有样本共用同一个集合。偏移量限制在 1 至 32，先比较集合大小，再检查能否覆盖每个样本。")
    for r in data["rounds"]:
        v=r["result"]
        if r["action"]=="optimize":
            st.subheader(f'上限 {v["limit"]:,} 的精确搜索')
            for col,label,key in zip(st.columns(3),["样本数","最少偏移量","最小集合数量"],["count","minimum","number"]):
                col.metric(label,f"{v[key]:,}")
            st.write("少一项的最佳方案仍有",v["lower"]["min_misses"],"例未解。")
            st.table([{"集合":i,"所选偏移量":", ".join(map(str,seq))} for i,seq in enumerate(v["sets"],1)])
            if v["truncated"]:
                st.caption("仅展示前八组。")
        elif r["action"]=="frontier" and v["first_impossible"]:
            st.info(f'从上限 {v["first_impossible"]:,} 起，所有八项方案都无法覆盖全部样本。')
        elif r["action"]=="synthesize":
            st.subheader("千万范围最小覆盖")
            st.success(f'{v["minimum"]} 个偏移量覆盖全部 {v["count"]:,} 个样本。')
            st.write("固定集合",", ".join(map(str,v["order"])))
            st.caption(f'下界由 {v["blocking_count"]} 个约束样本验证。仅限当前候选池与有限区间。')
    if data["id"]=="5e1b687553":
        st.subheader("最少需要多少个偏移量？")
        bounds=json.loads((HERE/"thresholds.json").read_text(encoding="utf8"))
        a,b=[r["first_impossible"] for r in bounds]
        cutoffs=[1_000_000,1_911_121,a,b,10_592_521]
        st.table([{"样本上限 N（含两端）":f"{lo:,} 至 {hi-1:,}","最少项数":k}
                  for k,(lo,hi) in enumerate(zip(cutoffs,cutoffs[1:]),8)])
        st.caption("补充计算在两个临界点分别穷举全部九项和十项组合。表中结论限于指定样本和候选池。")
        st.info("复核说明：只加入 27 仍漏两例，同时加入 14 和 27 才只漏 9,987,961。模型末轮的外推猜想在 10,592,521 处失败。")
    checks=[{"上限":r["args"]["limit"],"条件":f'至少 {r["args"]["minimum"]} 项模 {r["args"]["mod"]} 余 {r["args"]["residue"]}',"符合条件的集合":str(r["result"]["passing"])+"/"+str(r["result"]["total"])} for r in data["rounds"] if r["action"]=="pattern"]
    if checks:
        st.subheader("同余假设检验")
        st.table(checks)
    if data.get("prior_claim"):
        st.write("上一阶段的待检验猜想",data["prior_claim"])
    if st.button("离线复算所有数学步骤（无需 API）"):
        with st.spinner("正在复算，可能需要几分钟"):
            result=audit(path)
            st.success(f'已核对 {result["checked"]} 次计算。')
    st.caption("模型发言可能包含待证假设，实际计算以各轮工具返回的数值为准。")
if data.get("parent"):
    st.caption(f'继承 {data["parent"]} 的 {data["inherited"]} 次有效决策，原记录保持不变。')
if data["status"] in ("interrupted","running"):
    st.warning("尚未完成。确认原任务已停止后，可在左侧从当前记录继续。")
if data.get("diagnostics"):
    with st.expander("失败尝试与重试记录（不计入有效轮数）"):
        st.json(data["diagnostics"])
st.caption(f'{data["started"]} · {data["status"]} · 历史记忆 {len(data["memory"])} 条')
rows=[dict(轮次=i,偏移=str(r["args"]["order"]),样本=r["result"]["count"],
           智能体漏解=r["result"]["misses"],顺序漏解=r["result"]["baseline"])
      for i,r in enumerate(data["rounds"],1) if r["action"]=="test" and "count" in r["result"]]
if rows:
    st.dataframe(rows,hide_index=True,use_container_width=True)
    st.caption("各轮样本区间可能重叠。只在同一行比较两种策略。")
    if st.button("复算并在百万以上验证"):
        with st.spinner("重新执行数学工具"):
            audit(path)
            generate(path)
    if path.with_suffix(".audit.json").exists():
        a=json.loads(path.with_suffix(".audit.json").read_text(encoding="utf8"))
        st.subheader("复核区间 · 1,000,000 < n ≤ 1,200,000")
        for col,k,name in zip(st.columns(3),["count","misses","baseline"],["样本数","智能体漏解","顺序漏解"]):
            col.metric(name,a[k])
try:
    if not path.with_suffix(".pdf").exists() or path.stat().st_mtime > path.with_suffix(".pdf").stat().st_mtime:
        generate(path)
    st.download_button("下载研究报告 PDF",path.with_suffix(".pdf").read_bytes(),file_name=path.stem+".pdf")
except Exception:
    st.warning("PDF 暂未生成，请检查 ReportLab 和中文字体。运行记录已保留。")
st.download_button("下载运行记录",path.read_bytes(),file_name=path.name)
for i,r in enumerate(data["rounds"],1):
    with st.expander(f'{i:02} · {r["action"]}  {r["plan"]}',expanded=i==1):
        st.write("模型假设",r["hypothesis"])
        st.json({"参数":r["args"],"工具实测":r["result"]})
