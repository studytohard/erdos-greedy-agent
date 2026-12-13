import json
import tempfile
import unittest
from pathlib import Path

from lab.agent import run, experiment


class ResearchTests(unittest.TestCase):
    def test_interval(self):
        r=experiment("test",lo=25,limit=49,order=[1])
        self.assertEqual(r["count"],1)
        self.assertEqual(r["baseline"],r["misses"])
        with self.assertRaises(ValueError):
            experiment("test",lo=24,limit=1000,order=[2,2])

    def test_feedback_and_memory(self):
        seen=[]
        def fake(state):
            seen.append(len(state["previous"]))
            history=state["history"]
            n=len(history)
            if n==0 or n==3:
                action,args="finish",{}
            else:
                action,args="test",dict(lo=24,limit=100,order=[n])
            return dict(action=action,args=args,plan="test",hypothesis="test"),"fixture"
        with tempfile.TemporaryDirectory() as folder:
            for _ in range(2):
                path=run(folder=folder,steps=4,planner=fake)
                result=json.loads(Path(path).read_text(encoding="utf8"))
                self.assertIn("error",result["rounds"][0]["result"])
                self.assertEqual(result["status"],"finished")
            self.assertEqual(seen,[0]*4+[1]*4)

    def test_verified(self):
        self.assertEqual(experiment("inspect",n=12721)["first"],5)
