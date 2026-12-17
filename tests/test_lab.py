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
            if (n==0 and not state["correction"]) or n==2:
                action,args="finish",{}
            else:
                action,args="test",dict(lo=24,limit=100,order=[n+1])
            return dict(action=action,args=args,plan="test",hypothesis="test"),"fixture"
        with tempfile.TemporaryDirectory() as folder:
            for _ in range(2):
                path=run(folder=folder,steps=4,planner=fake)
                result=json.loads(Path(path).read_text(encoding="utf8"))
                self.assertEqual(len(result["diagnostics"]),1)
                self.assertEqual(len(result["rounds"]),3)
                self.assertEqual(result["status"],"finished")
            self.assertEqual(seen,[0]*4+[1]*4)

    def test_verified(self):
        self.assertEqual(experiment("inspect",n=12721)["first"],5)

    def test_format(self):
        from lab.agent import parse_reply
        self.assertEqual(parse_reply('~~~json\n{"action":"test"}\n~~~')["action"],"test")
        for raw in ("",None,'{} {}','{"action":'):
            with self.assertRaises(ValueError):
                parse_reply(raw)

    def test_resume_and_retry(self):
        def bad(state):
            raise ValueError("empty")
        def good(state):
            return dict(plan="plan",hypothesis="hyp",action="inspect",args=dict(n=49)),"mock"
        with tempfile.TemporaryDirectory() as folder:
            first=run(folder=folder,steps=1,planner=good)
            saved=first.read_bytes()
            next_path=run(folder=folder,steps=2,planner=bad,resume=first)
            data=json.loads(next_path.read_bytes())
            self.assertEqual(first.read_bytes(),saved)
            self.assertEqual((len(data["rounds"]),len(data["diagnostics"]),data["status"]),(1,3,"interrupted"))

    def test_swap_scores(self):
        order=[6,2,3]
        r=experiment("swap",lo=24,limit=5000,order=order,candidate=7)
        for score in r["scores"]:
            self.assertEqual(score["misses"],r["original"]-score["fixed"]+score["lost"])
