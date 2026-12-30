"""Analytic fixtures, error paths and optional real-video integration test."""

import json
import os
import unittest
from argparse import Namespace
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2 as cv
import numpy as np

from . import ball, grid, review, scale
from .__main__ import group_index, load_case, run
from .plane import Unobservable, project, segments


class GeometryTests(unittest.TestCase):
    def setUp(self):
        self.f = 850.0
        self.c = np.array([360.0, 640.0])
        self.h = 13.0
        sn, cs = np.sin(0.32), np.cos(0.32)
        K = np.array([[self.f, 0, 360], [0, self.f, 640], [0, 0, 1.0]])
        self.camera_matrix = K @ np.array([[1.0, 0.0, 0.0], [0.0, -sn, cs], [0.0, cs, sn]])
        self.T = np.linalg.inv(self.camera_matrix @ np.diag([1.0, 1.0, self.h]))

    def test_pinhole(self):
        C, h, A = scale.camera(self.T, self.f, self.c)
        np.testing.assert_allclose(C, 0.0, atol=1e-8)
        self.assertAlmostEqual(h, self.h)
        np.testing.assert_allclose(A @ np.r_[self.c, 1], [0, np.cos(0.32)], atol=1e-8)

    def test_sphere_off_axis(self):
        # Analytic rays intersecting a 42.67 mm sphere at an independently
        # specified position, on a floor with exactly 120 mm between seams.
        pitch = 0.12
        center = np.array([6.0, 22.0])
        r = 0.04267 / 2
        loc = np.r_[center * pitch, self.h * pitch - r]
        uv = self.camera_matrix @ loc
        uv = uv[:2] / uv[2]
        dy, dx = np.mgrid[-24:25, -24:25]
        samples = np.stack([dx + np.rint(uv[0]), dy + np.rint(uv[1]), np.ones_like(dx)], axis=2)
        rays = samples @ np.linalg.inv(self.camera_matrix).T
        rays /= np.linalg.norm(rays, axis=2, keepdims=True)
        dist = np.linalg.norm(np.cross(rays, loc), axis=2)
        patch = cv.GaussianBlur(np.where(dist < r, 245, 100).astype("uint8"), (5, 5), 0.8)
        imgs = {i: (patch, uv, 12.0) for i in range(8)}
        G = {i: self.T for i in imgs}
        p, s, _, _ = scale.recover(G, imgs, self.c, self.f)
        self.assertLess(abs(s - pitch), 0.006)
        np.testing.assert_allclose(p, center, atol=0.03)
        p, s, stats, _ = scale.recover(G, imgs, self.c, self.f, pitch_mm=120.0)
        self.assertAlmostEqual(s, pitch)
        self.assertEqual(stats["scale_source"], "measured_pitch")
        with self.assertRaisesRegex(Unobservable, "conflicts"):
            scale.recover(G, imgs, self.c, self.f, pitch_mm=200.0)
        with self.assertRaisesRegex(Unobservable, "insufficient_ball_edges"):
            scale.recover(G, {}, self.c, self.f)

    def test_link_quarter_turn_with_outliers(self):
        a = np.random.default_rng(17).normal(size=(120, 2)) * 5
        b = (a - [2.0, -4.0]) @ np.array([[0, -1], [1, 0]])
        b[:10] += 100
        H, err, _ = grid.link(np.eye(3), np.eye(3), a, b)
        self.assertLess(err, 0.0001)
        np.testing.assert_allclose(project(H, b[10:]), a[10:])

    def test_grid_recovery(self):
        # Half-length and double-length seams in two orthogonal directions.
        pts = []
        for i in range(-6, 7):
            for j in range(13, 30, 2):
                for step in ([1, 0], [0, 2]):
                    a, b = project(np.linalg.inv(self.T), [[i, j], np.array([i, j]) + step])
                    w = np.linalg.norm(b - a)
                    pts.append(np.r_[(a + b) / 2, (b - a) / w, w])
        Q = np.diag([1 / self.h, 1 / self.h, 1]) @ self.T
        T, support = grid.lattice(np.array(pts), Q)
        xy = project(T, project(np.linalg.inv(self.T), [[2, 16], [5, 20]]))
        self.assertAlmostEqual(np.linalg.norm(xy[1] - xy[0]), 5, places=3)
        self.assertGreater(support, 0.98)

    def test_rule_geometry(self):
        line = [np.array([[-7.0, 2.0], [8.0, 2.0]])]
        np.testing.assert_allclose(review.closest(line), [0.0, 2.0])
        target = np.array([0.0, 10.0])
        # x² + (2-10)² = 100. Nearest feasible point is in a segment interior.
        self.assertAlmostEqual(abs(review.closest(line, target)[0]), 6.0)
        self.assertIsNone(review.closest([np.array([[-1.0, 2.0], [1.0, 2.0]])], target))
        self.assertIsNone(review.closest([], target))

    def test_no_evidence(self):
        img = np.zeros((200, 200), np.uint8)
        self.assertEqual(ball.pick([], 29, 1)[1], "no_sustained_track")
        with self.assertRaises(Unobservable):
            segments(img, img)
        with self.assertRaises(Unobservable):
            project(np.zeros((3, 3)), [[2, 3]])
        with self.assertRaises(ValueError):
            review.in_image([[9999, 1]], self.c, 1.0)
        m = review.world({0: self.T}, np.array([0.0, 20.0]), 0.12, self.c, self.f, 1.0, {})
        self.assertEqual(m["targets_xy_m"], [])
        self.assertEqual(m["sides"], {})

    def test_fusion_demands_distinct_frames(self):
        from .fusion import fuse

        line = {"relative_grid_cells": [[-2, 5], [2, 5]]}
        self.assertEqual(fuse([dict(line, frame=1)] * 20, 1, np.eye(2)), [])
        runs = fuse([dict(line, frame=i) for i in range(8)], 1, np.eye(2))
        self.assertEqual(len(runs), 1)
        self.assertEqual(min(runs[0]["support_frames"]), 8)

    def test_boundary_coverage(self):
        from .evaluate import coverage

        matrices = {"1": np.eye(3).tolist(), "2": np.eye(3).tolist()}
        edge = {"frame": 1, "side": "A", "px": [[0.0, 1.0], [1.0, 1.0]]}
        near = {"frame": 1, "polyline_px": [[0.0, 1.1], [1.0, 1.1]]}
        self.assertEqual(coverage(matrices, [edge], [])["A"]["within_25cm"], 0)
        result = coverage(matrices, [edge], [near, near])["A"]
        self.assertEqual(result["within_25cm"], 5)
        self.assertEqual(result["within_25cm_two_frames"], 0)
        result = coverage(matrices, [edge], [near, {**near, "frame": 2}])["A"]
        self.assertEqual(result["within_25cm_two_frames"], 5)

    def test_integrity(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "groups.csv"
            p.write_text("file,group,split\na.mp4,id,train\nb.mp4,id,val\n")
            with self.assertRaisesRegex(ValueError, "leakage"):
                group_index(p)
            p.write_text('{"sha256":"wrong"}')
            with self.assertRaisesRegex(ValueError, "mismatch"):
                load_case(Path("other.mp4"), "correct", p)

    @unittest.skipUnless(
        os.environ.get("GOLFREF_REPLAY") == "1", "set GOLFREF_REPLAY=1 to decode repository clip"
    )
    def test_repository_replay(self):
        root = Path(__file__).resolve().parents[1]
        with TemporaryDirectory() as tmp:
            args = Namespace(
                input=root / "src/hole5.mp4",
                out=Path(tmp) / "run",
                case=root / "videogeo/hole05.json",
                groups=None,
                stress=False,
                portable=False,
                window=None,
            )
            cv.setNumThreads(4)
            self.assertEqual(run(args), 0)
            data = json.loads((args.out / "clip-001/review.json").read_text())
            self.assertEqual(data["status"], "geometry_for_review")
            self.assertFalse(data["allow_auto_issue"])
            self.assertIsNone(data["nearest_complete_relief_point"])
            self.assertGreater(data["track_count"], 110)
            self.assertEqual(data["grid_frames"], 187)
            self.assertTrue(105 < data["scale"]["pitch_mm_used"] < 145)
            auto = data["map"]["auto_sides"]
            self.assertEqual([s["nearer_scenarios"] for s in auto.values()], [9, 9, 0])
            sides = data["map"]["sides"]
            self.assertEqual([sides[k]["nearer_scenarios"] for k in "ABC"], [9, 9, 0])
            self.assertLess(max(c["error_px"] for c in data["map"]["checks"]), 30)


if __name__ == "__main__":
    unittest.main()
