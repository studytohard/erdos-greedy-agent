from itertools import combinations
import json
from pathlib import Path
import random
import tempfile
import unittest

from lab import agent,cover
from lab.verify_large import check_ten


class TestCover(unittest.TestCase):
    def test_small_universes(self):
        rng=random.Random(657)
        for _ in range(45):
            rows=[(i,rng.randint(1,127)) for i in range(12)]
            bits=cover.columns(rows,7)
            for k in range(1,8):
                counts={}
                for seq in combinations(range(1,8),k):
                    mask=sum(1<<(j-1) for j in seq)
                    counts[seq]=sum(not h & mask for n,h in rows)
                best=min(counts.values())
                stats=cover.closest(bits,len(rows),k)
                self.assertEqual(best,stats["min_misses"])
                self.assertEqual(stats["ties"],list(counts.values()).count(best))
                winners=[s for s,n in counts.items() if n==0]
                self.assertEqual(winners,cover.covers(rows,bits,k))
                if winners:
                    break

    def test_limits(self):
        self.assertEqual(len(cover.samples(1,10000000)),416666)
        self.assertEqual(len(cover.samples(8000000,10000000)),83333)
        self.assertEqual(list(cover.samples(25,49)),[49])
        for bad in [[0],[33],[True],[1,1],[]]:
            with self.assertRaises(ValueError):
                cover.verify_order(bad)
        with self.assertRaises(ValueError):
            cover.execute("optimize",limit=123456)
        with self.assertRaises(ValueError):
            cover.execute("pattern",limit=100000,mod=3,residue=3,minimum=1)

    def test_cert(self):
        order=[4,5,6,8,10,12,15,18]
        self.assertEqual(cover.certify(order,10000)["uncovered"],0)
        self.assertTrue(cover.certify([1],10000)["uncovered"]>0)
        self.assertIn(4,cover.execute("inspect",n=26569)["valid_offsets"])

    def test_mode_and_resume(self):
        def fake(state):
            return dict(action="inspect",args=dict(n=25 if not state["history"] else 49),
                        plan="inspect",hypothesis="example"),"mock"
        with tempfile.TemporaryDirectory() as folder:
            a=agent.run(mode="cover",steps=1,planner=fake,folder=folder)
            b=agent.run(resume=a,steps=1,planner=fake,folder=folder)
            record=json.loads(b.read_bytes())
            self.assertEqual(record["mode"],"cover")
            self.assertEqual(len(record["rounds"]),2)
            self.assertEqual(record["inherited"],1)

    def test_claims(self):
        root=Path(cover.__file__).parent
        run=json.loads((root/"minimum.json").read_bytes())
        self.assertEqual(len(run["rounds"]),16)
        solution=run["rounds"][-2]["result"]
        proof=json.loads((root/"large_check.json").read_bytes())
        self.assertEqual(solution["order"],proof["order"])
        self.assertEqual(proof["minimum"],11)
        self.assertEqual(proof["verified"],416666)
        self.assertEqual(proof["examined"],20160075)
        self.assertEqual(proof["ten_covers"],0)


    def test_thresholds_and_extension(self):
        from math import comb
        root=Path(cover.__file__).parent
        rows=json.loads((root/"thresholds.json").read_bytes())
        self.assertEqual([r["first_impossible"] for r in rows],[8173201,9504889])
        for r in rows:
            k=r["size"]
            self.assertEqual(len(set(r["order"])),k)
            self.assertEqual(r["combinations"],comb(32,k))
            self.assertEqual(max(r["blocking"]),r["first_impossible"])
            self.assertEqual(r["upper"]["verified"],len(cover.samples(1,r["first_impossible"]-1)))
            self.assertEqual(r["upper"]["uncovered"],0)
        ext=json.loads((root/"extension.json").read_bytes())
        self.assertEqual(ext["misses"],[10592521])
        n=ext["misses"][0]
        x,y,z=ext["repairs"][0]["xyz"]
        self.assertEqual(x,(n-1)//4+2)
        self.assertEqual(4*x*y*z,n*(x*y+x*z+y*z))
