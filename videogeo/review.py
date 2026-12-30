"""Geometry-only screening. An edge is neither a lie nor a relief area."""

import numpy as np

from .plane import Unobservable, project
from .scale import camera


def in_image(points, center, factor):
    px = np.asarray(points, float)
    if (
        px.ndim != 2
        or px.shape[1] != 2
        or not np.isfinite(px).all()
        or np.any(px < 0)
        or np.any(px * factor >= 2 * center + 0.5)
    ):
        raise ValueError("annotation_outside_image")
    return (px + 0.5) * factor - 0.5


def closest(segments, target=None):
    """Minimise distance to the origin over polylines, optionally excluding
    the open disk centred on a hypothetical hole through the original ball.
    Each segment's feasible minimum is an endpoint, foot or circle crossing.
    """
    best = None
    for line in segments:
        for a, b in zip(line, line[1:]):
            d = b - a
            den = float(d @ d)
            values = [0.0, 1.0]
            if den > 1e-12:
                values.append(-a @ d / den)
                if target is not None:
                    c = a - target
                    q = float(c @ d) / den
                    disc = q * q - (c @ c - target @ target) / den
                    if disc >= 0:
                        values.extend([-q - np.sqrt(disc), -q + np.sqrt(disc)])
            for v in values:
                if 0 <= v <= 1:
                    xy = a + v * d
                    if target is not None and (xy @ xy - 2 * xy @ target) < -1e-7:
                        continue
                    if best is None or xy @ xy < best @ best:
                        best = xy
    return best


def world(grid, ball, pitch, center, f, factor, case, offset_px=0):
    sweep = case.get("target_sweep")
    view = sweep["frame"] if sweep else max(grid)
    foot, _, rays = camera(grid[view], f, center)
    axis = rays @ np.r_[center, 1.0]
    axis /= np.linalg.norm(axis)
    R = np.stack([axis[::-1] * [1, -1], axis]).T

    def metric(x):
        return (x - ball) @ R * pitch

    def pixels(p):
        return in_image(p, center, factor)

    def convert(i, points):
        q = pixels(points)
        M = grid[i]
        den = np.c_[q, np.ones(len(q))] @ M[2]
        if (den <= 0).any():
            raise Unobservable("ground_point_above_horizon")
        return metric(project(M, q))

    edges = []
    by_side = {}
    checks = []
    for e in case.get("edges", []):
        if len(e["px"]) < 2:
            raise ValueError("edge_needs_two_points")
        pts = convert(e["frame"], np.array(e["px"]) + [0, offset_px])
        by_side.setdefault(e["side"], []).append(pts)
        edges.append(dict(side=e["side"], frame=e["frame"], xy_m=pts.round(4).tolist()))
    for c in case.get("checks", []):
        i, *a = c["a"]
        j, *b = c["b"]
        pred = project(np.linalg.inv(grid[j]) @ grid[i], pixels([a]))[0]
        err = np.linalg.norm(pred - pixels([b])[0]) / factor
        dist = np.linalg.norm(convert(i, [a]) - convert(j, [b]))
        checks.append(
            dict(
                label=c["name"],
                frames=[i, j],
                predicted_px=((pred + 0.5) / factor - 0.5).round(2).tolist(),
                error_px=round(float(err), 2),
                disagreement_m=round(float(dist), 3),
            )
        )
    targets = []
    if sweep:
        for uv in pixels(sweep["pixels"]):
            direction = rays @ np.r_[uv, 1.0]
            direction = direction @ R / np.linalg.norm(direction)
            for distance in sweep["ranges_from_camera_m"]:
                if not (0 < distance < 10000):
                    raise ValueError("invalid_scenario_range")
                targets.append(metric(foot) + direction * distance)
    sides = screen(by_side, targets)
    return dict(
        view_frame=view,
        camera_xy_m=metric(foot).round(4).tolist(),
        edges=edges,
        targets_xy_m=np.round(targets, 4).tolist(),
        sides=sides,
        checks=checks,
    )


def screen(by_side, targets):
    """Screen the closest part of each visible edge and the rest separately."""
    sides = {}
    for key, paths in by_side.items():
        xy = closest(paths)
        deltas = [np.linalg.norm(xy - t) - np.linalg.norm(t) for t in targets]
        allowed = [closest(paths, t) for t in targets]
        sides[key] = dict(
            nearest_edge_xy_m=xy.round(3).tolist(),
            edge_distance_m=round(float(np.linalg.norm(xy)), 3),
            delta_to_proxy_m=np.round(deltas, 3).tolist(),
            nearer_scenarios=int(np.sum(np.array(deltas) < 0)),
            min_edge_distance_not_nearer_m=[
                None if p is None else round(float(np.linalg.norm(p)), 3) for p in allowed
            ],
        )
    return sides


def sensitivity(data, crops, f, fs, factor, case, baseline):
    """Individual perturbations. Neither probabilities nor error bounds."""
    from .grid import solve
    from .scale import recover

    center = data[-1]
    first = min(baseline)
    variants = [
        ("baseline", f, 0, 0, 0, 0.70),
        ("boundary_up_5px", f, 0, -5, 0, 0.70),
        ("boundary_down_5px", f, 0, 5, 0, 0.70),
        ("diameter_minus_1px", f, -1, 0, 0, 0.70),
        ("diameter_plus_1px", f, 1, 0, 0, 0.70),
        ("weak_smoothing", f, 0, 0, 1600, 0.67),
        ("strong_smoothing", f, 0, 0, 25600, 0.75),
        ("focal_p10", float(np.percentile(fs, 10)), 0, 0, 6400, 0.70),
        ("focal_p90", float(np.percentile(fs, 90)), 0, 0, 6400, 0.70),
    ]
    runs = []
    for name, lens, bias, offset, strength, lower in variants:
        try:
            G = solve(*data, lens, first, strength, lower)[0] if strength else baseline
            ball, pitch, _, _ = recover(
                G,
                crops,
                center,
                lens,
                case.get("ball_mm", 42.67),
                case.get("pitch_mm"),
                bias * factor,
            )
            m = world(G, ball, pitch, center, lens, factor, case, offset)
            sides = {}
            for k, s in m["sides"].items():
                d = s["delta_to_proxy_m"]
                sides[k] = [s["edge_distance_m"], min(d) if d else None, max(d) if d else None]
            runs.append(dict(name=name, pitch_mm=round(pitch * 1000, 2), sides=sides))
        except (Unobservable, np.linalg.LinAlgError) as exc:
            runs.append(dict(name=name, rejected=str(exc)))
    return runs
