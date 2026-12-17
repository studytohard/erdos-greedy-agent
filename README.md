# LLM-MATH-AGENT

## 一组固定偏移量最少需要几项？

[三页研究报告](lab/minimum.pdf) · [第一阶段](lab/cover_run.json) · [第二阶段](lab/followup.json) · [完整决策和返回值](lab/minimum.json) · [临界点核验](lab/thresholds.json) · [千万范围核验](lab/large_check.json) · [外推检验](lab/extension.json)

原版实验比较同样选八项时还漏掉多少例。新版研究一个有限的最优化问题。对所有满足 25 ≤ n ≤ N、n ≡ 1 (mod 24) 的整数，共用一个偏移量集合 S ⊆ {1, …, 32}。每个 n 可用 S 中不同的 j。令 x = (n−1)/4 + j，要求存在正整数 y、z，使 4/n = 1/x + 1/y + 1/z。记 S 的最小大小为 m(N)。

| 样本上限 N（含端点） | m(N) | 一组达到最小值的偏移量 |
|---|---:|---|
| 1,000,000 到 1,911,120 | 8 | 4, 6, 8, 10, 12, 15, 18, 30 |
| 1,911,121 到 8,173,200 | 9 | 在上一行添加 7 |
| 8,173,201 到 9,504,888 | 10 | 再添加 27 |
| 9,504,889 到 10,592,520 | 11 | 再添加 1 |

上限为 100 万时，原顺序漏 12 例，原智能体漏 9 例，逐轮贪心漏 1 例，最优八项集合漏 0 例。上限为 1,000 万时，十一项方案的 416,666 组分母均通过整数等式核验。向上扩展到 1,200 万，这组方案仅漏 10,592,521。该数用 j = 2 可以分解。没有据此断定其他十一项集合也失败。以上结论只适用于规定的样本和偏移池，埃尔德什–施特劳斯猜想的一般情形仍待证明。

### 智能体做了什么

DeepSeek Flash 选择实验、提出假设、追查未覆盖的样本并根据实测结果决定下一步。三段记录合并后共 15 次有效数学工具调用和一次末轮总结，续跑继承的操作只算一次。第一阶段三次格式重试没有计入。模型猜测每个最小集合至少含三个 3 的倍数，在 100 万和 80 万时全部符合，在 50 万时有 6 组反例。模型末轮总结把只加 27 的漏解数写成 1，复算为 2。原始记录保留了这处错误。

Python 工具负责构造因子、搜索集合和复核。取最简分数 p/q = 4/n − 1/x 后，有 (py−q)(pz−q) = q²。独立复核用正因子枚举找分母，以 4xyz = n(xy+xz+yz) 检查每个解。若一小部分样本已经排除了某个长度的所有集合，则整个区间也不可能有该长度的解。通过反复加入漏解样本可缩小复核规模。

- [求解工具](lab/cover.py)与[约束生成程序](lab/refine.py)分工完成千万范围搜索。后者从 427 个样本开始，逐步补至 504 个。智能体调用 synthesize 时复用这些约束，重新求解并检查全体样本。
- [千万下界](lab/verify_large.py)用 8,803,369 强制选入 27，枚举剩余 20,160,075 种九项组合，无一能补齐其余 459 个样本。
- [补充计算](lab/thresholds.py)对两个临界点分别穷举 28,048,800 种九项组合和 64,512,240 种十项组合。[外推实验](lab/extension.py)单独检验最后一轮的假设。这两项离线工作没有计入模型轮数。

### 如何运行和复核

在仓库根目录用 Python 3.10 或更高版本运行。回放、复算和生成测试证书不需要密钥。大范围搜索和核验会占用较多内存，可能需要数分钟。CSV 参数可省略，指定时请使用尚不存在的文件路径。

```bash
python -m pip install -r lab/requirements.txt
python -m streamlit run lab/app.py --server.address 127.0.0.1
```

默认显示完整研究记录。可以展开逐轮决策，下载 PDF 和 JSON，或用下列命令逐项复核。

```bash
python lab/check.py lab/minimum.json
python lab/verify_cover.py --csv nine.csv
python lab/verify_large.py --csv eleven.csv
python lab/extension.py
python lab/thresholds.py --csv ten.csv
python lab/render.py lab/minimum.json
```

要从初始样本重新生成约束，可依次执行 `python lab/verify_cover.py --rebuild-core` 和 `python lab/refine.py`，会重写 blocking.json 与 large.json。生成 PDF 时可将 CJK_FONT 设为本地中文字体路径。

如需实时调用，先在本地配置 DEEPSEEK_API_KEY。运行会产生模型用量。将 RUN_ID 替换为实际保存的记录编号。

```bash
python lab/agent.py --mode cover --steps 10
python lab/agent.py --resume .lab/RUN_ID.json --steps 5
```

## 数论研究室 · DeepSeek 实时智能体

[本次真实运行的 PDF](lab/example.pdf) · [八轮原始记录](lab/example.json) · [独立复核](lab/example.audit.json) · [决策与工具](lab/agent.py)

输入目标后，DeepSeek 每轮接收实验历史，选择学习偏移、比较策略、检查反例或结束。
Python 限定工具和参数，SymPy 复核有理数等式。SQLite 在相同目标下提供最近两次运行的末次测试。
单次最多 15 个有效决策。解析或参数错误每轮最多重试两次，单次累计五次失败即暂停。失败记录保存在 diagnostics。工具错误会反馈给模型。预算耗尽、网络中断和模型主动结束分开记录。

### 失败恢复与替换实验

在侧栏选择历史记录，点击“从选中记录继续研究”。程序沿用原目标，复制成功的工具记录并生成新文件。旧记录不变。
命令行可使用 `python lab/agent.py --resume .lab/RUN_ID.json --steps 3`，请将 RUN_ID 换为本地记录编号。
新增 swap 工具逐项比较换入一个新偏移后修复和丢失的样本数。漏解总数持平时，候选序列仍需复验。

### 本地运行

在仓库根目录使用 Python 3.10+。安装依赖后即可免费回放。实时运行会调用付费 API。
默认模型为 deepseek-flash，使用环境变量 DEEPSEEK_API_KEY 或项目原有的本地 DeepSeek 配置。
可通过 LLM_MODEL 更换兼容模型。请勿提交密钥。报告默认使用 Windows 宋体，其他系统请设置 CJK_FONT 指向中文 TrueType 字体。

~~~sh
python -m pip install -r lab/requirements.txt
python -m streamlit run lab/app.py --server.address 127.0.0.1
# 或运行命令行实验
python lab/agent.py --steps 8
# 无需模型即可复算已发表的实验，并重新生成 PDF
python lab/check.py lab/example.json
python lab/render.py lab/example.json
~~~

运行记录、记忆和报告保存在本地 .lab/。运行相同目标时，历史测试摘要会随目标发给模型。
复核区间固定为 (1000000,1200000]，不可在反复查看后仍将它视为全新的独立样本。
本次示例第六轮 JSON 格式错误，第七轮恢复。第二轮与训练区间重叠。
最终序列 [6,2,3,1,5] 在额外的 8333 例上漏解 11 例，等长顺序搜索漏解 21 例。
反例仅否定给定序列的覆盖能力。实验没有证明或否定原猜想。

---



## 自适应分母搜索实验 · Erdős–Straus

[中文研究报告 PDF](adaptive/report.pdf) | [智能体代码](adaptive/research.py) | [完整迭代与分解证书](adaptive/results.json)

固定最多八轮，每轮从 1 到 32 中选择能覆盖最多剩余训练样本的偏移。
第七轮覆盖全部训练样本后停止。冻结顺序，在 200000 < n ≤ 1000000、
n ≡ 1 (mod 24) 的 33333 个整数上，与同样最多七次尝试的顺序搜索比较。
智能体漏掉 14 例，顺序搜索漏掉 33 例。双方各有优势样本，有限计算不构成猜想证明。

在仓库根目录运行 `python adaptive/research.py` 即可重新生成 results.json。
本实验复用原有 mathcore，采用确定性策略，无需 API 密钥。原有 LLM 实验保留在下方。
用 `python -m pip install -e .` 后执行 `python -m unittest discover -s tests` 可运行测试。
重排报告需安装 reportlab，执行 `python adaptive/report.py`，默认使用 Windows 宋体，
其他系统可设置 CJK_FONT 指向支持中文的 TrueType 字体。

---


**A real LLM-in-the-loop research agent for experimental mathematics.**

Unlike the earlier deterministic pipeline, this agent has no fixed 14-step
script. On every turn the LLM reads the current state, chooses the next tool,
and decides when to stop. The tools are certified: the model can choose *what*
to test, but it cannot write a number into the result without a tool call.

The recorded campaign uses `deepseek-chat`. Two runs are kept:

| run | goal | steps | time | key result |
|---|---|---|---|---|
| `runs/llm_open_v2` | open-ended small campaign | 8 | 12.7 s | model itself proposes the mod-3 rule; record 118801 |
| `runs/llm_full_v2` | deepen to 2×10⁷ | 8 | 123.8 s | zero-error audit; k=27; z/n³=194.281; CRT residues |

The first run is the evidence for autonomous rule discovery. The second run is
a guided validation/scale-up, not a second independent discovery.

See [`runs/llm_full_v2/report.md`](runs/llm_full_v2/report.md) and the PDF
[`report/report_llm.pdf`](report/report_llm.pdf).

---

## Why this is an agent, not a pipeline

The loop is:

```text
LLM proposes action
      ↓
tool executes + certificate
      ↓
observation returns to LLM
      ↓
LLM updates its plan
```

The first, open-ended run was not hardcoded. The model chose:

```text
scan(5000)
→ failure_profile(5000)
→ test_rule(mod 3, 5000)
→ test_rule(mod 3, 100,000)
→ scan(200,000)
→ record_certificate(118,801)
→ height_scan(200,000)
→ finish
```

The second run was a guided scale-up whose goal named the mod-3 rule, but the
model still chose the limits, the record to certificate, and the height range:

```text
scan(5000)
→ failure_profile(5000)
→ test_rule(mod 3, 5000)
→ test_rule(mod 3, 20,000,000)
→ scan(20,000,000)
→ record_certificate(8,803,369)
→ height_scan(1,000,000)
→ finish
```

The trace is in [`runs/llm_full_v2/trace.jsonl`](runs/llm_full_v2/trace.jsonl),
including the model's `thought` before each action.

---

## Architecture

```text
src/llm_agent/
  llm.py         # OpenAI-compatible client; JSON mode; retries
  mathcore.py    # certificate, greedy index, witness, scan, height
  tools.py       # tool registry exposed to the model
  agent.py       # LLM loop, state, hypotheses, trace, report
  cli.py         # command line
```

The model never gets raw Python execution. It can only call:

| tool | purpose |
|---|---|
| `scan(limit)` | distribution, records, failures |
| `failure_profile(limit)` | failures by residue + factorizations |
| `test_rule(conditions, limit)` | TP/FP/FN of a proposed rule |
| `record_certificate(n)` | full obstacle chain + exact witness |
| `height_scan(limit)` | top `z/n²`, `z/n³`, residues |
| `finish(findings)` | end the campaign |

All math results are computed in `mathcore.py`; the LLM only chooses actions.

---

## Setup

Python 3.10+; **no third-party dependencies** for the agent itself.

```bash
cd llm-math-agent
export DEEPSEEK_API_KEY="sk-..."       # or LLM_API_KEY
export LLM_MODEL="deepseek-chat"       # optional
export LLM_BASE_URL="https://api.deepseek.com"  # any OpenAI-compatible base
```

On this machine the client can also read the local DSH `DEEPSEEK_API_KEY`
fallback from `~/.dsh/.credentials.yaml`; do not commit that file.

## Run

```bash
export PYTHONPATH=src
python -m llm_agent.cli run --max-steps 10 --out runs/llm_full_v2
```

Custom goal:

```bash
python -m llm_agent.cli run \
  --max-steps 10 \
  --out runs/my_run \
  --goal "Run a campaign to n=2e7. Test the mod-3 rule, find the largest record, certificate it, height_scan 1e6, and finish."
```

## Recorded runs

`runs/llm_campaign/` — open-ended run: 8 steps, 19.2 s; model proposes mod-3
rule, tests it to 50,000, certificates `n=21,169`, height scan to 50,000.

`runs/llm_full_v2/` — guided scale-up: 8 steps, 123.8 s; 2×10⁷ audit, `k=27`,
`z/n³=194.281`, CRT residues.

Each run contains:

- `trace.jsonl` — model decisions + tool observations;
- `llm_calls.jsonl` — full prompts and raw responses (audit);
- `summary.json` — facts, hypotheses, findings;
- `report.md` — readable report.

Result: 8 steps, ~124 s, `deepseek-chat`.
`test_rule` at `2×10⁷`: TP=153,916, FP=0, FN=0.

## Guardrails

- The model's output must be a JSON action; invalid JSON gets an error message
  and a retry.
- Tool arguments are validated; unknown tools are rejected.
- Numeric claims are produced by `mathcore.py`, not by the model.
- `report.md` separates **verified tool facts** from **model's final narrative**.
- Finite checks are explicitly labelled as evidence, not proof.

## Limitations

- One mathematical domain (Erdős–Straus greedy obstructions).
- The model chooses among a fixed tool set; it cannot invent new tools yet.
- No formal proof assistant; the theorem is proved outside the loop.
- A real run costs a small number of LLM calls and several minutes of CPU for
  the 2×10⁷ scan.

## License

MIT.


[九轮续跑报告](lab/resumed.pdf) · [决策记录（省略本地记忆）](lab/resumed.json) · [复核结果](lab/resumed.audit.json)
