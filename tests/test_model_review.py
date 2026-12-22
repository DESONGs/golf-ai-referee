"""Offline contract checks only. No customer images and no paid inference."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

from dataset import bailian
from dataset.audit import direct, report
from dataset.export import export
from dataset.models import LABELS, digest
from dataset.prepare import dump
from dataset.refine import prompts
from dataset.vision import MODEL, request_for


def fixture(folder):
    data = dict(version=1, title="合成测试", labels=LABELS, clips=[])
    for n, split in enumerate(("train","val","test","train"),1):
        key = str(n)*64
        path = folder / f"sample{n}.jpg"
        im = np.full((250,180,3), n*24, np.uint8)
        cv2.circle(im, (50,50), 8, (255,255,255), -1)
        cv2.imwrite(str(path), im)
        s = dict(label="ball",points=[[42,50],[50,42],[58,50],[50,58]],score=.67)
        frame = dict(index=0,time=0.,id=key[:16]+"_0000000",w=180,h=250,reason="合成",
                     image=path.name,sha256=digest(path),hits={"ball":.67},auto=[s])
        data["clips"].append(dict(index=n,sha256=key,group=key,split=split,scanned=1,decoded=1,
            duration=1.,frames=[frame],asr=dict(text="DO_NOT_SHARE_AUDIO",state="ok")))
    data["id"]=hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()
    dump(folder/"project.json",data)
    return data


def vote():
    return dict(ready=True,present=["ball"],issues=[],summary="合成接口样例，仅供测试",
                items=[dict(id=1,label="ball",action="keep",certain=True,reason="合成正确目标")])


def reply(index=0):
    result = vote()
    if index == 3:
        result.update(ready=False,issues=["合成疑点"])
        result["items"][0].update(action="replace", certain=False,box=[234,168,322,232])
    return dict(usage=dict(prompt_tokens=2700,completion_tokens=380),responseId="synthetic",
                model=MODEL,content=json.dumps(result))


class AuditTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.p = Path(temp.name)
        self.d = fixture(self.p)
        self.frame=self.d["clips"][0]["frames"][0]

    def run_stub(self, fn, budget="1"):
        with patch("dataset.bailian.credentials",return_value=("test","local-only")), \
             patch("dataset.bailian.post",side_effect=fn) as http:
            bailian.run(self.p,self.d,budget,True)
            return http.call_count

    def test_input_whitelist_and_secret(self):
        self.frame["comment"]="NEVER_SEND"
        self.frame["guide"]={"answer":"NEVER_SEND"}
        raw,_=request_for(self.p,self.frame)
        self.assertNotIn(b"NEVER_SEND",raw)
        self.assertNotIn(b"DO_NOT_SHARE_AUDIO",raw)
        self.assertNotIn(self.frame["image"].encode(),raw)
        self.assertNotIn(self.frame["id"].encode(),raw)
        self.assertEqual(json.loads(raw)["model"],MODEL)
        with patch.dict("os.environ",{},clear=True):
            with self.assertRaisesRegex(ValueError,"未发送"):
                bailian.credentials(self.p)
            (self.p/".env.local").write_text("DASHSCOPE_API_KEY="+"a"*26+"\nDASHSCOPE_WORKSPACE_ID=a.badhost\n")
            with self.assertRaisesRegex(ValueError,"未发送"):
                bailian.credentials(self.p)

    def test_no_billing_on_plan_and_underfunded(self):
        with patch("dataset.bailian.post") as http:
            bailian.run(self.p,self.d,None,False)
            self.assertEqual(report(self.p,self.d)["stats"]["human"],4)
            with self.assertRaisesRegex(ValueError,"预算"):
                bailian.run(self.p,self.d,"0.01",True)
            http.assert_not_called()

    def test_orphaned_claim_is_not_retried(self):
        bailian.run(self.p,self.d,None)
        (self.p/"bailian"/(self.frame["id"]+".started")).write_text("{}")
        with self.assertRaisesRegex(ValueError,"状态未知"):
            self.run_stub(AssertionError("no retries"))

    def test_routes_receipts_replay_and_export(self):
        self.assertEqual(self.run_stub([reply(i) for i in range(4)]),4)
        self.assertEqual(self.run_stub(AssertionError("already billed")),0)
        res=report(self.p,self.d)
        self.assertEqual(res["stats"]["microCNY"],26000)
        self.assertEqual([f["route"] for f in res["frames"].values()],["auto","human","human","human"])
        self.assertEqual(res["stats"]["modelReady"],3)
        self.assertEqual(len(list(res["frames"].values())[-1]["shapes"][0]["points"]),20)
        # UI reports are not an authority for auto exports.
        dump(self.p/"audit.json",{"frames":"tampered"})
        out=self.p/"machine"
        summary=export(self.p,None,out,machine=True)
        self.assertEqual(summary["splits"],{"train":1})
        self.assertEqual(summary["purpose"],"auto-train")
        self.assertFalse(summary["humanVerified"])
        self.assertFalse((out/"data.yaml").exists())
        self.assertFalse((out/"images/val").exists())
        manual=self.p/"review.json"
        dump(manual,dict(version=1,project=self.d["id"],purpose="review",
                         frames={self.frame["id"]:dict(status="skip")}))
        with self.assertRaisesRegex(ValueError,"没有通过"):
            export(self.p,manual,self.p/"excluded",machine=True)
        # A cached response cannot be reassigned to another frame.
        path=self.p/"bailian"/(self.frame["id"]+".json")
        body=json.loads(path.read_text())
        dump(path,{**body,"requestHash":"corrupt"})
        self.assertEqual(report(self.p,self.d)["stats"]["human"],4)

    def test_failed_json_or_unmetered_cannot_pass(self):
        invalid=[dict(reply(),content="bad json"),dict(reply(),content="null"),
                 dict(reply(),content="{}"),dict(reply(),responseId=None)]
        self.run_stub(invalid)
        result=report(self.p,self.d)
        self.assertEqual(result["stats"]["human"],4)
        self.assertEqual(result["stats"]["auto"],0)
        with self.assertRaisesRegex(ValueError,"没有通过"):
            export(self.p,None,self.p/"invalid",machine=True)

    def test_routing_corrections_and_unresolved_cases(self):
        for split in ("val","test"):
            self.assertEqual(direct(self.frame,split,vote())["route"],"human")
        for attrs in [dict(ready=False),dict(present=["grass"]),dict(issues=["不明确"]),dict(items=[])]:
            v=vote()
            v.update(attrs)
            self.assertEqual(direct(self.frame,"train",v)["route"],"human")
        for attrs in [dict(certain=False),dict(action="delete"),dict(action="uncertain"),
                      dict(action="replace",box=[2,3,1100,20]),
                      dict(action="replace",polygon=[[1,1],[7,6],[1,7],[7,2]])]:
            v=vote()
            v["items"][0].update(attrs)
            self.assertEqual(direct(self.frame,"train",v)["route"],"human")
        v=vote()
        v["items"].append(dict(id=0,action="add",label="paving",certain=True,
                               polygon=[[0,500],[1000,500],[1000,1000],[0,1000]],reason="合成"))
        v["present"].append("paving")
        self.assertEqual(direct(self.frame,"train",v)["shapes"][1]["points"][0],[0,125])
        self.assertEqual(len(self.frame["auto"]),1)

    def test_cannot_upload_when_image_changed(self):
        (self.p/self.frame["image"]).write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError,"图像摘要"):
            self.run_stub(AssertionError("unexpected"))

    def test_sam_only_uses_localized_review_targets(self):
        image = np.full((250,180,3), 80, np.uint8)
        cv2.circle(image, (50,50), 3, (255,255,255), -1)
        # No automatic supplement based on a white spot or free-form text alone.
        ground = dict(label="paving", points=[[0,0],[179,0],[179,249],[0,249]])
        frame = dict(self.frame, auto=[ground])
        answer = vote()
        answer.update(ready=False, present=["paving"], issues=["可能漏球"])
        answer["items"][0]["label"] = "paving"
        def boxes():
            return list(prompts(image, frame, direct(frame, "train", answer)))
        self.assertEqual(boxes(), [])
        answer["present"].append("ball")
        self.assertEqual(boxes(), [(0,"ball",[47,47,54,54])])
        answer["items"].append(dict(id=0, action="add", label="ball", certain=True,
                                    box=[250,180,305,220], reason="有框"))
        self.assertEqual(boxes(), [(0,"ball",[45.,45.,54.9,55.])])
        answer["items"].pop()
        answer["present"].remove("ball")
        # A malformed redraw can still use the prelabel. A deletion never asks SAM to restore it.
        answer["items"][0]["action"] = "replace"
        self.assertEqual(boxes(), [(1,"paving",[0,0,179,249])])
        answer["items"][0]["action"] = "delete"
        self.assertEqual(boxes(), [])


if __name__=="__main__":
    unittest.main()
