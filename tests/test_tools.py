import unittest
from fractions import Fraction

from llm_agent.mathcore import (
    greedy_witness, record_certificate, scan, step_certificate, test_rule,
)
from llm_agent.agent import LLMResearchAgent


class TestMathTools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = scan(5000)

    def test_scan_baseline(self):
        self.assertEqual(self.res.distribution[1], 4924)
        self.assertEqual(self.res.records, [(49, 2), (1129, 3), (1201, 6)])

    def test_first_step_certificate(self):
        self.assertFalse(step_certificate(49, 1).success)
        self.assertTrue(step_certificate(49, 2).success)

    def test_rule_is_exact_on_5k(self):
        out = test_rule([
            {"object": "n", "mod": 3, "residue": 1},
            {"object": "x0", "mod": 3, "residue": 1},
        ], 5000)
        self.assertEqual((out["fp"], out["fn"]), (0, 0))
        self.assertEqual(out["tp"], 75)

    def test_record_certificate(self):
        rec = record_certificate(21169)
        self.assertEqual(rec["k"], 8)
        x, y, z = rec["x"], rec["y"], rec["z"]
        self.assertEqual(Fraction(1, x) + Fraction(1, y) + Fraction(1, z),
                         Fraction(4, 21169))

    def test_witness_exact(self):
        for n in range(2, 200):
            _, x, y, z, _, _ = greedy_witness(n)
            self.assertEqual(Fraction(1, x) + Fraction(1, y) + Fraction(1, z),
                             Fraction(4, n), msg=f"n={n}")


class TestParsing(unittest.TestCase):
    def test_parse_fenced_json(self):
        obj = LLMResearchAgent._parse_json('```json\n{"action":"scan","args":{"limit":5000}}\n```')
        self.assertEqual(obj["action"], "scan")


if __name__ == "__main__":
    unittest.main()
