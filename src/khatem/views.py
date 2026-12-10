"""Turn a vector drawing into endless fake photos of the same pattern.

build_maps(polys)         -> tile number, tile colour group and distance-to-edge, as small images
view(maps, rng, size)     -> one random fake photo: new colours, new angle, joints, light, blur, noise
"""
import math

import cv2
import numpy as np

cv2.setNumThreads(1)
RES = 640


def build_maps(polys):
    """polys: list of (colour, points). Returns None when the drawing is too small to use."""
    P = [np.array(p, np.float64) for _, p in polys]
    if len(P) < 4:
        return None
    allp = np.concatenate(P)
    lo, hi = allp.min(0), allp.max(0)
    k = (RES - 8) / max(hi - lo)
    off = (RES - (hi - lo) * k) / 2
    idx = np.zeros((RES, RES), np.int32)
    edge = np.full((RES, RES), 255, np.uint8)
    SH = 4
    cols = {}
    group = np.zeros(len(P) + 1, np.uint8)
    for i, ((c, _), p) in enumerate(zip(polys, P)):
        q = np.round(((p - lo) * k + off) * (1 << SH)).astype(np.int32)
        cv2.fillPoly(idx, [q], i + 1, cv2.LINE_8, SH)
        cv2.polylines(edge, [q], True, 0, 1, cv2.LINE_8, SH)
        group[i + 1] = cols.setdefault(tuple(round(v, 2) for v in c), len(cols) % 250) + 1
    inside = cv2.morphologyEx((idx > 0).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    # tiles left unpainted in the file are holes: fill everything inside the outer outline
    outer, _ = cv2.findContours(inside, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    inside = np.zeros_like(inside); cv2.drawContours(inside, outer, -1, 1, cv2.FILLED)
    inside = cv2.erode(inside, np.ones((3, 3), np.uint8))
    pad = cv2.copyMakeBorder(inside, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)
    room = cv2.distanceTransform(pad, cv2.DIST_L2, 5)[1:-1, 1:-1]  # how far each point is from the drawing's border
    dist = cv2.distanceTransform(edge, cv2.DIST_L2, 3)
    area = np.bincount(idx.ravel(), minlength=len(P) + 1)[1:]
    area = area[area > 0]
    if len(area):  # side of a typical tile, in map pixels: half of the surface is in tiles at least this big (thin bands count for little)
        s = np.sort(area)[::-1]; tile = float(np.sqrt(s[np.searchsorted(np.cumsum(s), s.sum() / 2)]))
    else:
        tile = 10.0
    return dict(idx=idx.astype(np.uint16), dist=np.clip(dist * 8, 0, 255).astype(np.uint8), room=np.clip(room, 0, 320).astype(np.uint16)[::4, ::4], group=group, tile=tile)


def palette(rng, n):
    """colours for n groups of tiles: glaze, stone, wood or plaster"""
    kind = rng.random()
    if kind < .45:  # glazed tiles
        base = np.array([[.86, .84, .76], [.05, .09, .33], [.04, .30, .20], [.78, .50, .10], [.07, .07, .08], [.10, .42, .50], [.48, .16, .08], [.93, .92, .88], [.30, .48, .30]])
    elif kind < .65:  # marble and stone
        base = np.array([[.85, .82, .76], [.45, .16, .12], [.14, .14, .15], [.72, .58, .38], [.60, .57, .52], [.35, .38, .33], [.90, .88, .84]])
    elif kind < .85:  # carved wood, plaster, brick: nearly one colour
        h = np.array([rng.uniform(.35, .85), rng.uniform(.28, .75), rng.uniform(.18, .62)])
        base = np.clip(h[None] * rng.uniform(.7, 1.25, (8, 1)), 0, 1)
    else:
        base = rng.uniform(.03, .97, (9, 3))
    pick = rng.integers(0, len(base), n)
    if n > 1 and len(set(pick.tolist())) == 1 and kind < .65:
        pick[0] = (pick[0] + 1) % len(base)
    return np.clip(base[pick] + rng.normal(0, .04, (n, 3)), 0, 1)


def view(m, rng, size=128, hard=1.0):
    # how much of the drawing is seen: between about 5 and 17 tiles across, kept inside the drawing
    top = float(m["room"].max())
    w = min(rng.uniform(5, 17) * m["tile"], RES * .9)
    w = min(w, top * 1.65) if rng.random() < .9 else min(w, top * 2.1)
    ok = np.flatnonzero(m["room"] >= min(w * .6, top * .97))
    k = int(ok[rng.integers(len(ok))]); cy, cx = (k // (RES // 4)) * 4 + 2, (k % (RES // 4)) * 4 + 2
    a = rng.uniform(0, 2 * math.pi)
    c, s = math.cos(a), math.sin(a)
    sq = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]], np.float32) * w / 2
    sq = sq * np.array([1, rng.uniform(.75, 1.0)], np.float32) + rng.uniform(-.12, .12, (4, 2)) * w * hard
    src = (sq @ np.array([[c, s], [-s, c]], np.float32) + [cx, cy]).astype(np.float32)
    dst = np.array([[0, 0], [size, 0], [size, size], [0, size]], np.float32)
    if rng.random() < .5:
        dst = dst[[1, 0, 3, 2]].copy()  # mirror image: the same pattern seen from the other side
    H = cv2.getPerspectiveTransform(src, dst)
    big = size * 2
    H2 = np.diag([2., 2., 1.]) @ H
    idx = cv2.warpPerspective(m["idx"], H2, (big, big), flags=cv2.INTER_NEAREST).astype(np.int64)
    dist = cv2.warpPerspective(m["dist"], H2, (big, big), flags=cv2.INTER_LINEAR).astype(np.float32) / 8
    n = int(m["group"].max())
    pal = palette(rng, n + 1)
    grp = m["group"].copy()
    if rng.random() < .25:  # some walls merge two colour groups
        a, b = rng.integers(1, n + 1, 2); grp[grp == a] = b
    tilecol = np.zeros((len(grp), 3), np.float32)
    tilecol[0] = pal[n]  # the unpainted tiles share one colour
    tilecol[1:] = pal[grp[1:].astype(int) - 1]
    tilecol[1:] *= rng.normal(1, rng.uniform(.01, .13), (len(grp) - 1, 1)).clip(.5, 1.5)
    img = tilecol[idx]
    # joints, or wide bands as in strapwork
    t = m["tile"]
    r = rng.random()
    width = rng.uniform(.4, 1.3) if r < .55 else rng.uniform(.04, .11) * t if r < .9 else 0.0
    joint = np.array([rng.uniform(.5, .95)] * 3) * [1, .97, .9] if rng.random() < .65 else np.array([rng.uniform(.05, .35)] * 3)
    if width:
        f = np.clip(width + .5 - dist, 0, 1)[..., None]
        img = img * (1 - f) + joint * f
        if r >= .55 and rng.random() < .6:  # dark outline on both sides of a band
            g = np.clip(1 - np.abs(dist - width) / .9, 0, 1)[..., None] * .7
            img = img * (1 - g) + img * .25 * g
    if rng.random() < .5:  # relief: one side lit, one side in shadow
        d = np.clip(dist, 0, width + rng.uniform(1, 3)); gx = cv2.Sobel(d, cv2.CV_32F, 1, 0); gy = cv2.Sobel(d, cv2.CV_32F, 0, 1)
        a = rng.uniform(0, 6.28); img = img * (1 + (gx * math.cos(a) + gy * math.sin(a))[..., None] * rng.uniform(.02, .09))
    img = cv2.resize(img.astype(np.float32), (size, size), interpolation=cv2.INTER_AREA)
    # light across the wall, stains, blur, noise, camera
    yy, xx = np.mgrid[0:size, 0:size] / size - .5
    a = rng.uniform(0, 6.28); img = img * (1 + rng.uniform(0, .8) * (xx * math.cos(a) + yy * math.sin(a)))[..., None]
    blot = cv2.resize(rng.normal(0, 1, (6, 6)).astype(np.float32), (size, size), interpolation=cv2.INTER_CUBIC)
    img = img * (1 + rng.uniform(0, .16) * blot)[..., None]
    img = (img * rng.uniform(.65, 1.35) + rng.uniform(-.05, .1)) * np.array([rng.uniform(.88, 1.12), 1, rng.uniform(.82, 1.12)])
    if rng.random() < .6:
        img = cv2.GaussianBlur(img, (0, 0), rng.uniform(.3, 1.3))
    img = img + rng.normal(0, rng.uniform(.004, .05), img.shape)
    if rng.random() < .15:
        img = np.repeat(img.mean(-1, keepdims=True), 3, -1)
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)
