"""Fit a rectangular paving lattice without assuming its physical dimensions."""

import numpy as np

from .plane import Unobservable, ground, project, smooth_horizons


def lattice(seams, Q):
    # Determine seam spacing per camera height by maximising periodicity.
    # A fourth moment treats both axes of herringbone pavers equally.
    a = seams[:, :2]
    d = seams[:, 2:4]
    w = seams[:, 4]
    P = project(Q, a)
    D = project(Q, a + d) - P
    z = D[:, 0] + 1j * D[:, 1]
    z /= np.abs(z)
    theta = np.angle(np.sum(w * z**4)) / 4
    fit = []
    freq = np.arange(9.0, 21.0, 0.08)
    for r in theta + np.deg2rad(np.arange(-1.2, 1.21, 0.3)):
        pr = (P[:, 0] + 1j * P[:, 1]) * np.exp(-1j * r)
        u = z * np.exp(-1j * r)
        score = []
        sh = []
        for x, dev in [(pr.real, u.real), (pr.imag, u.imag)]:
            k = (np.abs(dev) < 0.055) & (np.abs(x) < 5) & (np.linalg.norm(P, axis=1) < 6)
            spec = np.exp(2j * np.pi * x[k, None] * freq)
            W = w[k] @ spec / max(1, w[k].sum())
            score.append(np.abs(W))
            sh.append(np.angle(W) / (2 * np.pi))
        s = score[0] + score[1]
        j = np.argmax(s)
        fit.append((s[j], freq[j], r, sh[0][j], sh[1][j]))
    sc, h, r, ox, oy = max(fit)
    c = np.cos(r) * h
    s = np.sin(r) * h
    T = np.array([[c, s, -ox], [-s, c, -oy], [0, 0, 1.0]]) @ Q
    # Refine an image-to-grid homography using only the coordinate normal
    # to each seam. Endpoints should share the same integer coordinate.
    for it in range(6):
        pl = project(T, a)
        t1 = project(T, a + w[:, None] * d * 0.5)
        t2 = project(T, a - w[:, None] * d * 0.5)
        diff = np.abs(t1 - t2)
        k = diff.argmin(axis=1)
        dev = np.min(diff, axis=1) / (np.linalg.norm(t1 - t2, axis=1) + 0.0001)
        mask = (dev < 0.10) & (np.linalg.norm(P, axis=1) < 6)
        if min(np.bincount(k[mask], minlength=2)) < 7:
            raise Unobservable("weak_grid_axis")
        q = np.vstack([t1[mask], t2[mask]])
        axis = np.tile(k[mask], 2)
        pp = pl[mask][np.arange(mask.sum()), k[mask]]
        target = np.tile(pp.round(), 2)
        res = target - q[np.arange(len(q)), axis]
        wt = np.tile(w[mask] ** 0.5, 2) / (1 + (res / (0.18 if it < 2 else 0.12)) ** 2)
        b = np.c_[q, np.ones(len(q))]
        J = np.c_[b * (axis == 0)[:, None], b * (axis == 1)[:, None], -q * target[:, None]]
        dx = np.linalg.lstsq(J * wt[:, None], res * wt, rcond=None)[0]
        T = (np.eye(3) + np.r_[dx, 0].reshape(3, 3)) @ T
    support = float(np.mean(np.abs(res) < 0.15))
    if sc < 0.62 or support < 0.50:
        raise Unobservable("no_regular_grid")
    return T, support


def link(U, V, a, b):
    # Local axes are interchangeable; recover the right quarter-turn and
    # integer offset. Do not integrate unconstrained homographies through a pan.
    p = project(U, a)
    q = project(V, b)

    def score(j):
        R = np.linalg.matrix_power(np.array([[0, -1], [1, 0]]), j)
        diff = p - q @ R.T
        t = np.median(diff, axis=0)
        return np.median(np.linalg.norm(diff - t, axis=1)), j, t, R

    scatter, j, t, R = min(score(j) for j in range(4))
    h = np.eye(3)
    h[:2, :2] = R
    h[:2, 2] = np.round(t)
    err = np.linalg.norm(p - project(h, q), axis=1)
    return h, float(np.median(err)), float(max(abs(t - h[:2, 2])))


def solve(lines, horizons, links, center, f, first, strength=6400, lower=0.70):
    hs = smooth_horizons(horizons, links, center, strength)
    grid = {}
    diag = []
    prev = None
    S = np.eye(3)
    for i, (ls, hor) in enumerate(zip(lines, hs)):
        try:
            T, support = lattice(ls, ground(f, hor, center))
            error = offset = 0.0
            if i:
                _, _, a, b = links[i - 1]
                # Favour near-camera joints. Their pixel-to-grid Jacobian is
                # better conditioned and they are less sensitive to slope.
                k = (a[:, 1] > center[1] * 2 * lower) & (b[:, 1] > center[1] * 2 * lower)
                if k.sum() < 25:
                    raise Unobservable("insufficient_near_overlap")
                shift, error, offset = link(prev, T, a[k], b[k])
                if error > 0.50 or offset > 0.45:
                    raise Unobservable("ambiguous_grid_step")
                S = S @ shift
        except Unobservable as e:
            raise Unobservable(f"{e}@{i+first}") from e
        grid[i + first] = S @ T
        diag.append(
            dict(
                frame=i + first,
                support=round(support, 4),
                link_cells=round(error, 4),
                phase_cells=round(offset, 4),
            )
        )
        prev = T
    return grid, diag
