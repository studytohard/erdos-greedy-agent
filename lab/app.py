import json
import sys
from pathlib import Path
import streamlit as st

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from agent import GOAL, ROOT, run, LLMError
from render import generate
from check import audit

st.set_page_config(page_title="数论研究室",layout="wide")
st.title("数论研究室 · Erdős–Straus")
st.latex(r"\frac4n=\frac1x+\frac1y+\frac1z,\quad x=\frac{n+4j-1}{4}")
st.caption("研究范围为 n ≥ 25 且 n ≡ 1 (mod 24)。未找到分解只意味着当前偏移序列未覆盖该样本。")
files=sorted((ROOT/".lab").glob("*.json"),key=lambda p:-p.stat().st_mtime)
choices={}
choices.update({p.stem:p for p in files if not p.name.endswith(".audit.json")})
choices["续跑示例 · 9 轮"]=HERE/"resumed.json"
choices["已完成的 DeepSeek 示例"]=HERE/"example.json"
with st.sidebar:
    st.header("研究设置")
    goal=st.text_area("研究目标",GOAL,height=150,max_chars=300)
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
            path=run(goal,steps,resume=path if resume else None,callback=lambda r: st.write(r["action"],r["plan"],r["result"]))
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
