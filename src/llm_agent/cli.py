"""CLI for the LLM-in-the-loop math agent."""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

from .agent import LLMResearchAgent
from .llm import LLMConfig


DEFAULT_GOAL = """Run a short research campaign on the greedy-obstruction
formulation of the Erdos-Straus equation. Start with a small scan, inspect the
failure profile, propose and test at least one rule, then scan a larger range
for records, certificate the largest record, inspect height extremes, and
finish with 4-6 findings supported by tool outputs. Treat finite checks as
evidence, not proof."""


def main(argv=None):
    p = argparse.ArgumentParser(prog="llm-math-agent",
                                description="LLM planner + certified math tools")
    p.add_argument("run", nargs="?", default="run")
    p.add_argument("--out", type=Path, default=None)
    p.add_argument("--max-steps", type=int, default=12)
    p.add_argument("--model", default=None)
    p.add_argument("--base-url", default=None)
    p.add_argument("--goal", default=DEFAULT_GOAL)
    args = p.parse_args(argv)

    cfg = LLMConfig.from_env()
    if args.model:
        cfg.model = args.model
    if args.base_url:
        cfg.base_url = args.base_url

    out = args.out or Path("runs") / ("llm_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    agent = LLMResearchAgent(cfg, out_dir=out, max_steps=args.max_steps)
    print(f"model={cfg.model} base={cfg.base_url} out={out}")
    print("This run makes real LLM calls. Ctrl+C to stop.")
    summary = agent.run(args.goal, max_steps=args.max_steps)
    print(f"\nreport: {out / 'report.md'}")
    print(f"summary: {out / 'summary.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
