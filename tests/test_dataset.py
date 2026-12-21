"""Small deterministic checks of dataset boundaries, independent of model accuracy."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import cv2
import numpy as np

from dataset.export import collect, export, validate
from dataset.models import LABELS, digest
from dataset.prepare import dump, sample, select, sources


class PipelineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.p = Path(temp.name)
        self.obj = dict(label="ball", points=[[1, 1], [5, 1], [5, 5], [1, 5]])
        data = dict(version=1, labels=LABELS, clips=[])
        self.rec = dict(version=1, purpose="review", frames={})
        self.ids = []
        for i, split in enumerate(["train", "val"]):
            key = str(i) * 64
            sid = key[:16] + "_0000000"
            self.ids.append(sid)
            im = self.p / (sid + ".jpg")
            cv2.imwrite(str(im), np.full((20, 10, 3), i * 80, dtype=np.uint8))
            frame = dict(id=sid, image=im.name, sha256=digest(im), index=0, time=0,
                         w=10, h=20, auto=[self.obj])
            data["clips"].append(dict(index=i, group=key, sha256=key, split=split, frames=[frame]))
            self.rec["frames"][sid] = dict(shapes=[copy.deepcopy(self.obj)], status="pending")
        data["id"] = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
        self.rec["project"] = data["id"]
        self.data = data
        self.a, self.b = self.rec["frames"].values()
        dump(self.p / "project.json", data)

    def build(self, name="out"):
        dump(self.p / "review.json", self.rec)
        return export(self.p, self.p / "review.json", self.p / name)

    def test_explicit_negatives_and_both_formats(self):
        self.a["status"] = "approved"
        self.b.update(status="negative", shapes=[])
        result = self.build()
        self.assertEqual(result["splits"], {"train": 1, "val": 1})
        self.assertTrue((self.p / "out/data.yaml").exists())
        self.assertEqual(next((self.p / "out/labels/val").glob("*.txt")).read_text(), "")
        parts = next((self.p / "out/labels/train").glob("*.txt")).read_text().split()
        self.assertEqual(list(map(float, parts[:3])), [0, .1, .05])
        coco = json.loads((self.p / "out/instances_train.json").read_text())
        item = coco["annotations"][0]
        self.assertEqual([item["area"], item["category_id"], item["bbox"]], [16, 1, [1, 1, 4, 4]])
        with self.assertRaises(ValueError):
            self.build()

    def test_drafts_not_ground_truth(self):
        for status in ("pending", "edited", "skip"):
            self.a["status"] = status
            with self.assertRaises(ValueError):
                self.build()
        self.a["status"] = "approved"
        self.assertFalse(self.build()["independentValidation"])
        self.assertFalse((self.p / "out/data.yaml").exists())
        self.assertIn("val: null", (self.p / "out/samples.yaml").read_text())

    def test_invalid_geometry(self):
        for pts in ([[1, 1], [4, 5], [7, 1], [1, 4]], [[0, 0], [0, 5], [0, 7]],
                    [[1, 2], [11, 3], [2, 8]], [[1, 2], [float("nan"), 3], [2, 8]]):
            with self.assertRaises(ValueError):
                validate(dict(label="ball", points=pts), 10, 10)

    def test_wrong_identity_mixed_review_and_missing_labels(self):
        self.a["status"] = "approved"
        for prop, value in (("version", 0), ("project", "bad"), ("purpose", "example")):
            with self.assertRaises(ValueError):
                collect(self.p, self.data, {**self.rec, prop: value})
        self.a.update(status="negative")
        with self.assertRaises(ValueError):
            self.build()
        self.a.update(status="approved", shapes=[])
        with self.assertRaises(ValueError):
            self.build()
        self.assertFalse((self.p / "out").exists())

    def test_changed_image_cannot_be_exported(self):
        self.a["status"] = "approved"
        (self.p / (self.ids[0] + ".jpg")).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "原图已变化"):
            self.build()

    def test_duplicate_and_cross_split_group(self):
        (self.p / "a.mov").write_bytes(b"a")
        (self.p / "b.mp4").write_bytes(b"a")
        self.assertEqual(list(map(len, sources(self.p))), [1, 1])
        groups = self.p / "groups.csv"
        groups.write_text("file,group,split\na.mov,case1,train\nb.mp4,case1,val\n")
        with self.assertRaisesRegex(ValueError, "同组跨集合"):
            sources(self.p, groups)

    def test_timeline_sampling_and_speech_have_no_label_authority(self):
        rows = [dict(index=i, time=i/20, quality=.7, hits={},
                     thumb=np.full((8, 8), 10 * i, np.uint8)) for i in range(20)]
        self.assertEqual(len(sample(rows, [], 5)), 5)
        self.assertGreater(len(sample(rows, [[.2, "球"]], 5)), 5)
        self.assertTrue(all(not r["hits"] for r in rows))
        rows[14]["hits"]["ball"] = .5
        chosen = select(rows, 2)
        self.assertIn(14, [r["index"] for r in chosen])
        self.assertTrue(any("ball" not in r["hits"] for r in chosen))


if __name__ == "__main__":
    unittest.main()
