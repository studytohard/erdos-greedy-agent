# LLM-MATH-AGENT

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

