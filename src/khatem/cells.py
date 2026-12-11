"""Repeat cells: the piece of a drawing that, moved along two directions, rebuilds the whole pattern.

find(polys)            -> {"kind": "repeats" | "border" | "drawn", "a": [x, y] | None, "b": [x, y] | None}
cell(polys, a, b)      -> the tiles of one cell: (index, colour, points), the index being the paint order
fill(cell, a, b, box)  -> the cell repeated over a box, painted in the drawing's own order
check(polys, a, b)     -> the share of the drawing that the repeated cell paints the same

The shifts are found on a render of the drawing, for all shifts at once (FFT), then made exact on the
tiles themselves. python -m khatem.cells measures the 1,335 drawings into data/library/cells.json.
"""
import argparse
import json
import math
import sys
import time
from collections import Counter

import cv2
import numpy as np
from scipy import fft
from scipy.spatial import cKDTree

from khatem import catalogue, paths, tiles

CHECK = 0.95
SIZE, PAD, SH = 512, 4, 4        # raster's longest side and margin, in pixels; sub-pixel bits for OpenCV
AGREE, OVERLAP, NEAR = .9, .25, 4  # a candidate shift: agreement, overlap, and distance from no shift (pixels)
ANGLE = 10                       # b lies at least this many degrees off a's line
EDGE = .01                       # tiles this close to the cell's edge (in cell lengths) may come twice
SHARE = .5                       # a shift must move this share of the tiles onto tiles of the same colour and area


def colour_key(c) -> tuple:
    return tuple(round(float(v), 2) for v in c)


def numbering(polys) -> dict:
    """Colour groups (colours rounded to two decimals), numbered from 3 in order of first use."""
    g = {}
    for c, _ in polys:
        g.setdefault(colour_key(c), 3 + len(g))
    return g


def box_of(polys) -> tuple:
    p = np.concatenate([np.asarray(q, float) for _, q in polys])
    (x0, y0), (x1, y1) = p.min(0), p.max(0)
    return float(x0), float(y0), float(x1), float(y1)


def scale(box, size=SIZE) -> float:
    """Pixels per drawing unit when box is fitted to the raster."""
    return (size - 2 * PAD) / max(box[2] - box[0], box[3] - box[1])


def raster(polys, box, size=SIZE, groups=None) -> np.ndarray:
    """The drawing as numbers: 0 outside its outline, 1 on tile edges, 2 where nothing is painted inside it,
    and 3 and up for its colour groups. Polygons are filled in the drawing's order, then every outline is
    drawn 2 pixels wide, so a drawing in one colour still shows its tiles."""
    groups = numbering(polys) if groups is None else groups
    k = scale(box, size); x0, y0, x1, y1 = box
    img = np.zeros((int(round((y1 - y0) * k)) + 2 * PAD, int(round((x1 - x0) * k)) + 2 * PAD), np.int32)
    pts = [np.round(((np.asarray(p, float) - (x0, y0)) * k + PAD) * (1 << SH)).astype(np.int32) for _, p in polys]
    for (c, _), q in zip(polys, pts):
        cv2.fillPoly(img, [q], int(groups[colour_key(c)]), cv2.LINE_8, SH)
    cv2.polylines(img, pts, True, 1, 2, cv2.LINE_8, SH)
    painted = cv2.morphologyEx((img > 0).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    outer, _ = cv2.findContours(painted, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    inside = np.zeros_like(painted); cv2.drawContours(inside, outer, -1, 1, cv2.FILLED)
    img[(img == 0) & (inside > 0)] = 2
    return img


def agreement(img) -> tuple:
    """For every shift (centred): the share of overlapping inside pixels whose values agree, and the overlap's share of the inside."""
    P = (2 * img.shape[0], 2 * img.shape[1])
    def auto(m):
        f = fft.rfft2(m.astype(np.float32), P)
        return fft.fftshift(fft.irfft2(f * np.conj(f), P))
    over = auto(img > 0); same = sum(auto(img == v) for v in np.unique(img[img > 0]))
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(over > 1, same / over, 0), over / (img > 0).sum()


def candidates(M, O) -> np.ndarray:
    """Local peaks (5 by 5) of agreement at least AGREE with overlap at least OVERLAP, NEAR pixels or more from no shift,
    as (x, y) shifts in pixels, shortest first."""
    top = cv2.dilate(M.astype(np.float32), np.ones((5, 5), np.uint8))
    ys, xs = np.nonzero((M >= AGREE) & (O >= OVERLAP) & (M >= top - 1e-6))
    D = np.stack([xs - M.shape[1] // 2, ys - M.shape[0] // 2], 1).astype(float)
    L = np.hypot(D[:, 0], D[:, 1])
    return D[L >= NEAR][np.argsort(L[L >= NEAR], kind="stable")]


def cross(a, b) -> float:
    return float(a[0] * b[1] - a[1] * b[0])


def reduce(a, b) -> tuple:
    """Gauss reduction: the two shortest vectors of the lattice a and b make."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    for _ in range(50):
        if b @ b < a @ a:
            a, b = b, a
        m = round(float(a @ b) / float(a @ a))
        if m == 0:
            break
        b = b - m * a
    return a, b


def features(polys) -> tuple:
    """Each tile's centroid, area and colour group, and a tree to find centroids fast."""
    C, A = np.zeros((len(polys), 2)), np.zeros(len(polys))
    for i, (_, p) in enumerate(polys):
        p = np.asarray(p, float); x, y = p[:, 0], p[:, 1]; xn, yn = np.roll(x, -1), np.roll(y, -1)
        w = x * yn - xn * y; a = w.sum() / 2
        C[i] = p.mean(0) if abs(a) < 1e-12 else (((x + xn) * w).sum() / (6 * a), ((y + yn) * w).sum() / (6 * a))
        A[i] = abs(a)
    return C, A, [colour_key(c) for c, _ in polys], cKDTree(C)


def same_tile(F, i, j) -> bool:
    A, G = F[1], F[2]
    return G[i] == G[j] and abs(A[i] - A[j]) <= .02 * max(A[i], A[j], 1e-12)


def pairs(F, v, tol) -> list:
    """(i, offset) for tiles i and j of one colour and area (within 2%) whose centroids differ by v, within tol."""
    C = F[0]
    return [(i, C[j] - C[i]) for i, js in enumerate(F[3].query_ball_point(C + v, tol)) for j in js if j != i and same_tile(F, i, j)]


def share(F, v, tol, box) -> float:
    """The share of the tiles whose centroid, moved by v, stays in the box and lands on a tile of the same colour and area."""
    m = F[0] + v; x0, y0, x1, y1 = box
    stay = ((m[:, 0] >= x0) & (m[:, 0] <= x1) & (m[:, 1] >= y0) & (m[:, 1] <= y1)).sum()
    return len({i for i, _ in pairs(F, v, tol)}) / max(1, stay)


def refine(F, v, tol) -> np.ndarray:
    """The shift v made exact: the median offset between tiles of one colour and area (within 2%)
    whose centroids differ by v, within tol. With fewer than 3 such pairs, v as it is."""
    offs = [d for _, d in pairs(F, v, tol)]
    return np.median(offs, 0) if len(offs) >= 3 else np.asarray(v, float)


def off_line(a, d) -> bool:
    return abs(cross(a, d)) >= math.sin(math.radians(ANGLE)) * np.hypot(*a) * np.hypot(*d)


def find(polys) -> dict:
    """The drawing's repeat. "repeats": two shifts a and b whose cell, repeated, paints the drawing again
    (check at least CHECK); "border": one shift only; "drawn": no repeat to trust. Shifts are in drawing units."""
    drawn = {"kind": "drawn", "a": None, "b": None}
    if len(polys) < 2:
        return drawn
    box = box_of(polys); k = scale(box)
    D = candidates(*agreement(raster(polys, box)))
    if not len(D):
        return drawn
    F = features(polys); a = b = None
    for d in D:  # shortest first; the render alone can't tell a near miss in a drawing of one colour, the tiles can
        if (a is None or off_line(a, d)) and share(F, d / k, 2 / k, box) >= SHARE:
            if a is None:
                a = d
            else:
                b = d; break
    if a is None:  # no shift moves the tiles onto each other: trust the render, and let the check decide
        a = D[0]; b = next((d for d in D[1:] if off_line(a, d)), None)
    if b is None:
        return {"kind": "border", "a": refine(F, a / k, 2 / k).tolist(), "b": None}
    a, b = reduce(a, b)
    a, b = reduce(refine(F, a / k, 2 / k), refine(F, b / k, 2 / k))
    score = check(polys, a, b)
    if score < CHECK:
        return {**drawn, "check": round(score, 4)}
    return {"kind": "repeats", "a": a.tolist(), "b": b.tolist(), "check": round(score, 4)}


def corner(polys, a, b) -> np.ndarray:
    """o, the corner of the cell centred on the drawing's middle."""
    x0, y0, x1, y1 = box_of(polys)
    return np.array([(x0 + x1) / 2, (y0 + y1) / 2]) - (np.asarray(a, float) + np.asarray(b, float)) / 2


def cell(polys, a, b) -> list:
    """The tiles whose centroid falls in o + s·a + t·b, 0 <= s, t < 1, the cell centred on the drawing's middle,
    as (index, colour, points) in the drawing's order. A tile on the cell's edge is kept once."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    o = corner(polys, a, b)
    F = features(polys)
    st = (F[0] - o) @ np.linalg.inv(np.column_stack([a, b])).T
    pick = np.flatnonzero(((st >= -EDGE) & (st < 1 + EDGE)).all(1))
    keep = []
    for i in sorted(pick, key=lambda i: st[i].sum()):  # of two copies a cell apart, the one nearer the corner o stays
        if (np.minimum(np.abs(st[i]), np.abs(st[i] - 1)) < 2 * EDGE).any():
            twin = any(same_tile(F, i, j) and np.abs(st[i] - st[j] - np.round(st[i] - st[j])).max() < 2 * EDGE
                       and np.abs(np.round(st[i] - st[j])).max() > 0 for j in keep)
            if twin:
                continue
        keep.append(int(i))
    return [(i, polys[i][0], [(float(x), float(y)) for x, y in polys[i][1]]) for i in sorted(keep)]


def fill(cell, a, b, box) -> list:
    """The cell moved by every lattice vector whose copy reaches into box = (x0, y0, x1, y1), sorted by index,
    so each layer is painted where the drawing paints it."""
    if not cell:
        return []
    a, b = np.asarray(a, float), np.asarray(b, float)
    pts = np.concatenate([np.asarray(p, float) for _, _, p in cell]); lo, hi = pts.min(0), pts.max(0)
    x0, y0, x1, y1 = box
    corners = np.array([[x0 - hi[0], y0 - hi[1]], [x1 - lo[0], y0 - hi[1]], [x0 - hi[0], y1 - lo[1]], [x1 - lo[0], y1 - lo[1]]])
    mn = corners @ np.linalg.inv(np.column_stack([a, b])).T
    (m0, n0), (m1, n1) = np.floor(mn.min(0)).astype(int) - 1, np.ceil(mn.max(0)).astype(int) + 1
    out = []
    for m in range(m0, m1 + 1):
        for n in range(n0, n1 + 1):
            dx, dy = m * a + n * b
            if lo[0] + dx < x1 and hi[0] + dx > x0 and lo[1] + dy < y1 and hi[1] + dy > y0:
                out += [(i, c, [(x + dx, y + dy) for x, y in p]) for i, c, p in cell]
    return sorted(out, key=lambda t: t[0])


def check(polys, a, b) -> float:
    """Renders the drawing and its cell repeated over the drawing's box, and returns the share of pixels that agree
    inside the drawing's outline, one cell length or more from its border (never more than half its depth,
    so a drawing of two by two cells keeps its middle). 0 when no such pixel exists."""
    box, groups = box_of(polys), numbering(polys)
    one = raster(polys, box, groups=groups)
    two = raster([(c, p) for _, c, p in fill(cell(polys, a, b), a, b, box)], box, groups=groups)
    depth = cv2.distanceTransform((one > 0).astype(np.uint8), cv2.DIST_L2, 5)
    margin = min(max(np.hypot(*a), np.hypot(*b)) * scale(box), depth.max() / 2)
    region = depth >= max(margin, 1)
    return float((one[region] == two[region]).mean()) if region.any() else 0.0


def main(argv=None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    argparse.ArgumentParser(prog="python -m khatem.cells", description="Repeat cells of the 1,335 drawings, into data/library/cells.json.").parse_args(argv)
    out, t0 = {}, time.time()
    for k, pid in enumerate(catalogue.mediterranean_ids()):
        try:
            out[pid] = find(tiles.read_pdf(catalogue.drawing(pid))[0])
        except Exception as e:  # no drawing, or one that fails to read
            out[pid] = {"kind": "drawn", "a": None, "b": None, "error": repr(e)[:80]}
        if k % 200 == 199:
            print(f"{k + 1} drawings in {time.time() - t0:.0f} s", flush=True)
    paths.LIBRARY.mkdir(parents=True, exist_ok=True)
    (paths.LIBRARY / "cells.json").write_text(json.dumps(out), encoding="utf-8")
    kinds = Counter(v["kind"] for v in out.values())
    print(f"{len(out)} drawings in {time.time() - t0:.0f} s: {kinds['repeats']} repeat, {kinds['border']} borders, "
          f"{kinds['drawn']} as drawn ({sum('error' in v for v in out.values())} could not be read)")


if __name__ == "__main__":
    main()
