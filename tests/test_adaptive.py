import unittest

from adaptive.research import CoverageAgent, get_spf, witness, evaluate


class AgentTests(unittest.TestCase):
    def test_order_changes_with_data(self):
        spf = get_spf(500000)
        self.assertEqual(CoverageAgent([358801], [1, 8], spf).learn(1), [1])
        self.assertEqual(CoverageAgent([219409], [1, 8], spf).learn(1), [8])

    def test_no_progress(self):
        agent = CoverageAgent([219409], [1, 2, 3], get_spf(220000))
        self.assertEqual(agent.learn(3), [])
        self.assertEqual(agent.pending, {219409})

    def test_certificate(self):
        spf = get_spf(220000)
        rows, misses = evaluate([219409], list(range(1, 8)), spf)
        self.assertEqual(misses, {219409})
        self.assertEqual(len(rows), 7)
        self.assertIsNone(witness(219409, 7, spf))
        x, y, z = witness(219409, 8, spf)
        self.assertEqual(4*x*y*z, 219409*(x*y+x*z+y*z))
