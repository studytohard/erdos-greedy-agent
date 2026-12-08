"""Tool registry exposed to the LLM.

Tools are deterministic and certificate-based. The LLM chooses a tool and its
arguments; it never gets to write a number into the final result directly.
"""

from __future__ import annotations

from typing import Dict, List

from . import mathcore


class ToolError(RuntimeError):
    pass


class Tools:
    def __init__(self, max_scan: int = 20_000_000):
        self.max_scan = max_scan
        self._scan_cache = {}

    def _scan(self, limit: int) -> mathcore.ScanResult:
        if limit not in self._scan_cache:
            self._scan_cache[limit] = mathcore.scan(limit)
        return self._scan_cache[limit]

    def execute(self, action: str, args: dict) -> dict:
        if action == "scan":
            limit = int(args.get("limit", 5000))
            if not (2 <= limit <= self.max_scan):
                raise ToolError(f"limit must be 2..{self.max_scan}")
            res = self._scan(limit)
            return {
                "tool": "scan",
                "limit": limit,
                "seconds": round(res.seconds, 2),
                "distribution": {str(k): v for k, v in sorted(res.distribution.items())},
                "record_count": len(res.records),
                "records": [{"n": n, "k": k} for n, k in res.records],
                "failure_count": len(res.failures),
            }
        if action == "failure_profile":
            limit = int(args.get("limit", 50000))
            if not (2 <= limit <= 2_000_000):
                raise ToolError("failure_profile limit must be <= 2,000,000")
            return mathcore.failure_profile(limit)
        if action == "test_rule":
            conditions = args.get("conditions") or []
            limit = int(args.get("limit", 50000))
            if not (2 <= limit <= self.max_scan):
                raise ToolError(f"limit must be 2..{self.max_scan}")
            if not isinstance(conditions, list) or not conditions:
                raise ToolError("conditions must be a non-empty list")
            for c in conditions:
                if c.get("object") not in ("n", "x0"):
                    raise ToolError("condition.object must be 'n' or 'x0'")
                if int(c.get("mod", 0)) < 2 or not (0 <= int(c.get("residue", -1)) < int(c["mod"])):
                    raise ToolError("condition.mod/residue invalid")
            res = mathcore.test_rule(conditions, limit)
            res["tool"] = "test_rule"
            res["conditions"] = conditions
            return res
        if action == "record_certificate":
            n = int(args.get("n", 0))
            if not (2 <= n <= self.max_scan):
                raise ToolError("n out of range")
            data = mathcore.record_certificate(n)
            data["tool"] = "record_certificate"
            return data
        if action == "height_scan":
            limit = int(args.get("limit", 1_000_000))
            if not (2 <= limit <= 2_000_000):
                raise ToolError("height_scan limit must be <= 2,000,000")
            data = mathcore.height_scan(limit)
            data["tool"] = "height_scan"
            return data
        if action == "finish":
            return {"tool": "finish", "findings": args.get("findings", [])}
        raise ToolError(f"unknown action: {action}")

    @staticmethod
    def describe() -> str:
        return """
Available tools (choose exactly one per turn):

1) scan
   args: {"limit": int}
   Computes k(n) for 2 <= n <= limit. Returns distribution, records, failure count.
   Use small limits first (e.g. 5000), then grow.

2) failure_profile
   args: {"limit": int}
   For n <= limit, returns failure count, failure counts by n mod 12, and sample
   failures with the prime factorizations of n and x0=(n+3)//4.
   Use this to look for structure.

3) test_rule
   args: {"limit": int, "conditions": [
       {"object": "n"|"x0", "mod": int, "residue": int}, ...
   ]}
   A condition means: every prime factor of the chosen object is congruent to
   residue modulo mod. Conditions are ANDed. The rule predicts k(n)>1.
   Returns tp/fp/fn/tn and first false positive/negative.
   Example: [{"object":"n","mod":3,"residue":1},
             {"object":"x0","mod":3,"residue":1}]

4) record_certificate
   args: {"n": int}
   Recomputes the full greedy chain for n, and returns the explicit witness
   (x,y,z) with exact rational verification. Use it on a discovered record.

5) height_scan
   args: {"limit": int}
   Computes z(n) for n <= limit and returns the largest z/n^2, z/n^3, plus
   residues mod 19 and 52 for the top z/n^3 cases.

6) finish
   args: {"findings": [string, ...]}
   Ends the campaign. Findings must be supported by tool outputs.
""".strip()
