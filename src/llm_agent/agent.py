"""LLM-in-the-loop research agent.

The model is the planner: it reads the current state and chooses one tool call
per turn.  The tools are certified; the model's narrative is kept separate from
the verified facts.
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from .llm import LLMClient, LLMConfig, LLMError
from .tools import Tools, ToolError


SYSTEM_PROMPT = """You are an autonomous mathematical research agent with a
certified tool layer. Your job is to run a short, honest research campaign on
the greedy-obstruction formulation of the Erdos-Straus equation.

Mathematical setting:
For n == 1 (mod 4), let x_j = (n+4j-1)/4 and a_j = 4j-1. The greedy index k(n)
is the first j for which 4/n = 1/x_j + 1/y + 1/z has a solution with
x_j <= y <= z. z(n) is the largest denominator in the first witness. For
n != 1 (mod 4), k(n)=1. The obstacle chain is a_1,...,a_{k-1}.

Terminology: a "mod-3 rule" means EVERY PRIME FACTOR of the chosen object is
congruent to 1 modulo 3. Never abbreviate that as "n == 1 (mod 3)".

You must not invent numbers. Every numeric claim in your final findings must
come from a tool observation. Finite verification is not a proof; label
conjectures as conjectures.

Each turn, return ONLY a JSON object with these keys:
{
  "thought": "short reason for the next move",
  "hypothesis": "optional hypothesis being considered",
  "action": "scan | failure_profile | test_rule | record_certificate | height_scan | finish",
  "args": { ... }
}

Do not include markdown fences or text outside the JSON object.

Suggested campaign (adapt as needed):
1. scan a small range (e.g. 5000);
2. failure_profile on the same range to inspect the failures;
3. propose a residue/prime-factor rule and test_rule it;
4. if it survives, scan a larger range and inspect records;
5. record_certificate the largest record;
6. height_scan a moderate range and inspect extremes;
7. finish with 4-6 findings supported by tool outputs.

Tools are listed in the user message. Stay within the step budget. Prefer
finishing with a clear, honest summary over repeating a scan.
"""


@dataclass
class Hypothesis:
    id: str
    statement: str
    status: str = "proposed"
    evidence: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class AgentState:
    facts: List[str] = field(default_factory=list)
    hypotheses: List[Hypothesis] = field(default_factory=list)
    last_observation: Optional[dict] = None

    def add_fact(self, text: str, limit: int = 40):
        self.facts.append(text)
        if len(self.facts) > limit:
            self.facts = self.facts[-limit:]

    def add_hypothesis(self, statement: str, status: str, evidence: str) -> Hypothesis:
        h = Hypothesis(f"H{len(self.hypotheses)+1}", statement, status, evidence)
        self.hypotheses.append(h)
        return h

    def summary(self, max_facts: int = 12) -> dict:
        return {
            "facts": self.facts[-max_facts:],
            "hypotheses": [h.to_dict() for h in self.hypotheses[-8:]],
        }


class LLMResearchAgent:
    def __init__(self, config: Optional[LLMConfig] = None,
                 out_dir: Path = Path("runs/llm_run"),
                 max_steps: int = 12):
        self.config = config or LLMConfig.from_env()
        self.client = LLMClient(self.config)
        self.tools = Tools()
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.max_steps = max_steps
        self.state = AgentState()
        self.trace: List[dict] = []
        self.calls: List[dict] = []
        self.started = time.time()
        self.run_id = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")

    # -- persistence -----------------------------------------------------
    def _write_jsonl(self, path: Path, rec: dict):
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def _log(self, step: int, thought: str, hypothesis: str, action: str,
             args: dict, observation: dict, usage: dict):
        rec = {
            "step": step,
            "thought": thought,
            "hypothesis": hypothesis,
            "action": action,
            "args": args,
            "observation": observation,
            "usage": usage,
        }
        self.trace.append(rec)
        self._write_jsonl(self.out_dir / "trace.jsonl", rec)
        print(f"[{step:02d}] {action} {json.dumps(args, ensure_ascii=False)}")
        print("     thought:", thought[:160])
        print("     obs:", json.dumps(observation, ensure_ascii=False)[:220])

    # -- message helpers -------------------------------------------------
    def _observation_message(self, observation: dict) -> str:
        obs = json.dumps(observation, ensure_ascii=False)
        if len(obs) > 6000:
            obs = obs[:6000] + "...[truncated]"
        state = json.dumps(self.state.summary(), ensure_ascii=False)
        return (
            "TOOL OBSERVATION:\n" + obs +
            "\n\nCURRENT STATE:\n" + state +
            "\n\nChoose the next action. Return only JSON."
        )

    @staticmethod
    def _parse_json(content: str) -> dict:
        content = content.strip()
        if content.startswith("```"):
            content = content.strip("`")
            if content.startswith("json"):
                content = content[4:]
        start = content.find("{")
        end = content.rfind("}")
        if start < 0 or end < start:
            raise ValueError("no JSON object in response")
        return json.loads(content[start:end + 1])

    # -- main loop -------------------------------------------------------
    def run(self, goal: str, max_steps: Optional[int] = None) -> dict:
        max_steps = max_steps or self.max_steps
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content":
                f"RESEARCH GOAL:\n{goal}\n\nTOOLS:\n{self.tools.describe()}\n\n"
                "Begin. Return only the JSON action object."},
        ]
        final = None
        for step in range(1, max_steps + 1):
            try:
                reply = self.client.chat(messages, json_mode=True)
            except LLMError as e:
                self._write_jsonl(self.out_dir / "errors.jsonl", {"step": step, "error": str(e)})
                raise
            content = reply["content"]
            self._write_jsonl(self.out_dir / "llm_calls.jsonl", {
                "step": step, "messages": messages, "response": content,
                "usage": reply,
            })
            try:
                action = self._parse_json(content)
            except Exception as e:
                err = f"Could not parse JSON: {e}. Return only a JSON object."
                messages.append({"role": "assistant", "content": content})
                messages.append({"role": "user", "content": err})
                self._log(step, "(parse error)", "", "parse_error", {}, {"error": err},
                          {"prompt_tokens": reply["prompt_tokens"],
                           "completion_tokens": reply["completion_tokens"]})
                continue

            thought = str(action.get("thought", ""))
            hypothesis = str(action.get("hypothesis", ""))
            act_name = action.get("action", "")
            args = action.get("args", {}) or {}
            if not isinstance(args, dict):
                args = {}

            messages.append({"role": "assistant", "content": content})

            if act_name == "finish":
                findings = args.get("findings", [])
                if not isinstance(findings, list):
                    findings = [str(findings)]
                final = {"findings": [str(x) for x in findings]}
                self._log(step, thought, hypothesis, "finish", args,
                          {"findings": final["findings"]},
                          {"prompt_tokens": reply["prompt_tokens"],
                           "completion_tokens": reply["completion_tokens"]})
                break

            try:
                obs = self.tools.execute(act_name, args)
            except (ToolError, Exception) as e:
                obs = {"error": f"{type(e).__name__}: {e}"}
                messages.append({"role": "user", "content": self._observation_message(obs)})
                self._log(step, thought, hypothesis, act_name, args, obs,
                          {"prompt_tokens": reply["prompt_tokens"],
                           "completion_tokens": reply["completion_tokens"]})
                continue

            self._update_state(act_name, args, obs, hypothesis)
            messages.append({"role": "user", "content": self._observation_message(obs)})
            self._log(step, thought, hypothesis, act_name, args, obs,
                      {"prompt_tokens": reply["prompt_tokens"],
                       "completion_tokens": reply["completion_tokens"]})

        if final is None:
            final = {"findings": ["Step budget exhausted before finish."]}
        return self.finish(final)

    # -- reflection ------------------------------------------------------
    def _update_state(self, action: str, args: dict, obs: dict, hypothesis: str):
        if action == "scan":
            recs = obs.get("records", [])
            last = recs[-1] if recs else None
            self.state.add_fact(
                f"scan({obs.get('limit')}): failures={obs.get('failure_count')}, "
                f"records={len(recs)}, last_record={last}."
            )
        elif action == "failure_profile":
            self.state.add_fact(
                f"failure_profile({obs.get('limit')}): failures={obs.get('failure_count')}, "
                f"by_mod_12={obs.get('by_mod_12')}."
            )
        elif action == "test_rule":
            ok = obs.get("fp") == 0 and obs.get("fn") == 0
            status = "supported" if ok else "rejected"
            parts = []
            for c in obs.get("conditions", []):
                parts.append(
                    f"all prime factors of {c.get('object')} ≡ "
                    f"{c.get('residue')} (mod {c.get('mod')})"
                )
            desc = " AND ".join(parts)
            stmt = hypothesis or f"{desc} predicts k(n)>1"
            self.state.add_hypothesis(stmt, status,
                                      f"tp={obs.get('tp')} fp={obs.get('fp')} "
                                      f"fn={obs.get('fn')} at limit={obs.get('limit')}")
            self.state.add_fact(
                f"test_rule({obs.get('limit')}) [{desc}]: tp={obs.get('tp')}, "
                f"fp={obs.get('fp')}, fn={obs.get('fn')}, first_fp={obs.get('first_fp')}, "
                f"first_fn={obs.get('first_fn')}."
            )
        elif action == "record_certificate":
            self.state.add_fact(
                f"record n={obs.get('n')}: k={obs.get('k')}, witness=("
                f"{obs.get('x')},{obs.get('y')},{obs.get('z')}), chain_len="
                f"{len(obs.get('chain', []))}."
            )
        elif action == "height_scan":
            top = (obs.get("top_z3") or [{}])[0]
            self.state.add_fact(
                f"height_scan({obs.get('limit')}): count_z>n^3={obs.get('count_z_gt_n3')}, "
                f"top z/n^3={top.get('z_over_n3')} at n={top.get('n')}, "
                f"n mod19={top.get('n_mod_19')}, n mod52={top.get('n_mod_52')}."
            )

    # -- output ----------------------------------------------------------
    def finish(self, final: dict) -> dict:
        elapsed = round(time.time() - self.started, 2)
        summary = {
            "run_id": self.run_id,
            "goal": "greedy obstructions for Erdos-Straus",
            "model": self.config.model,
            "base_url": self.config.base_url,
            "steps": len(self.trace),
            "elapsed_seconds": elapsed,
            "facts": self.state.facts,
            "hypotheses": [h.to_dict() for h in self.state.hypotheses],
            "findings": final["findings"],
            "trace": self.trace,
        }
        (self.out_dir / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        lines = [
            "# LLM-in-the-loop research run",
            "",
            f"- model: `{self.config.model}`",
            f"- steps: {len(self.trace)}",
            f"- elapsed: {elapsed}s",
            "",
            "## Verified tool facts",
            "",
        ]
        lines += [f"- {x}" for x in self.state.facts] or ["- (none)"]
        lines += ["", "## Hypotheses", ""]
        if self.state.hypotheses:
            for h in self.state.hypotheses:
                lines.append(f"- **{h.id}** [{h.status}] {h.statement} — {h.evidence}")
        else:
            lines.append("- (none)")
        lines += ["", "## Model's final narrative (not a verified source)", ""]
        lines += [f"- {x}" for x in final["findings"]] or ["- (none)"]
        lines += ["", "## Caveat", "",
                  "This is a finite experimental run selected by an LLM. "
                  "It is not a proof of the Erdos-Straus conjecture."]
        (self.out_dir / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        trace_lines = ["# LLM trace", "",
                       "| step | thought | action | args | observation |",
                       "|---:|---|---|---|---|"]
        for r in self.trace:
            thought = str(r.get("thought", "")).replace("|", "/")
            obs = json.dumps(r.get("observation", {}), ensure_ascii=False).replace("|", "/")
            args = json.dumps(r.get("args", {}), ensure_ascii=False).replace("|", "/")
            trace_lines.append(f"| {r['step']} | {thought} | `{r['action']}` | `{args}` | {obs[:500]} |")
        (self.out_dir / "trace.md").write_text("\n".join(trace_lines) + "\n", encoding="utf-8")
        print(f"\nrun complete: {self.out_dir}")
        print(f"steps={len(self.trace)} elapsed={elapsed}s")
        return summary
