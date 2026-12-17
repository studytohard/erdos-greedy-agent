# LLM-MATH-AGENT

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
