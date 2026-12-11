"""Fake photos of the drawings, made on the graphics card so the processor stays almost free.

Moved from research/scripts/train_fast.py. Since then the caller picks the device, each of the nine
effects can be turned off (batch(..., off=...)), and walls that hold no library pattern can be added.

python -m khatem.fakes check-none   keeps the pattern-free walls whose tile shapes no library drawing has,
                                    and writes data/maps/none.json
"""
import argparse
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn.functional as F

from khatem import catalogue, paths, tiles, views

SIZE, R = 160, 640
EFFECTS = ("perspective", "joints", "relief", "light", "stains", "shadow", "edge", "colour", "blur")
NONE_KINDS = ("plain", "brick", "square", "hexagon", "triangle")

GLAZE = np.array([[.86, .84, .76], [.05, .09, .33], [.04, .30, .20], [.78, .50, .10], [.07, .07, .08], [.10, .42, .50], [.48, .16, .08], [.93, .92, .88], [.30, .48, .30]])
STONE = np.array([[.85, .82, .76], [.45, .16, .12], [.14, .14, .15], [.72, .58, .38], [.60, .57, .52], [.35, .38, .33], [.90, .88, .84]])


def none_polys(kind: str) -> list:
    """A drawing of a wall with no library pattern, about twelve tiles across, all in one colour group.

    Only whole tiles: the edge is ragged rather than cut, so no half tile counts as a second shape.
    """
    h = math.sqrt(3)
    if kind == "plain":
        cells = []
    elif kind == "square":
        cells = [[(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)] for j in range(12) for i in range(12)]
    elif kind == "brick":  # running bond: each row moved by half a brick
        cells = [[(x, j), (x + 2, j), (x + 2, j + 1), (x, j + 1)] for j in range(24) for x in (2 * i + j % 2 for i in range(12))]
    elif kind == "hexagon":
        cells = [[(1.5 * i + math.cos(k * math.pi / 3), h * (j + i % 2 / 2) + math.sin(k * math.pi / 3)) for k in range(6)]
                 for j in range(12) for i in range(12)]
    elif kind == "triangle":
        cells = []
        for j in range(14):
            y0, y1, s = j * h / 2, (j + 1) * h / 2, j % 2 / 2
            cells += [[(s + i, y0), (s + i + 1, y0), (s + i + .5, y1)] for i in range(12)]
            cells += [[(s + i + .5, y1), (s + i + 1.5, y1), (s + i + 1, y0)] for i in range(11)]
    else:
        raise ValueError(f"unknown wall {kind!r}: the walls are {', '.join(NONE_KINDS)}")
    return [((.8, .8, .8), p) for p in cells]


def none_maps(kind: str) -> dict:
    """The maps of views.build_maps for a pattern-free wall. A plain wall is one tile with no edge, so no joint is drawn."""
    if kind != "plain":
        return views.build_maps(none_polys(kind))
    pad = cv2.copyMakeBorder(np.ones((R, R), np.uint8), 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)
    room = cv2.distanceTransform(pad, cv2.DIST_L2, 5)[1:-1, 1:-1]  # as build_maps measures it
    return dict(idx=np.ones((R, R), np.uint16), dist=np.full((R, R), 255, np.uint8),
                room=np.clip(room, 0, 320).astype(np.uint16)[::4, ::4], group=np.array([0, 1], np.uint8), tile=40.0)


def check_none(library: dict) -> tuple:
    """(kinds that may be used, {kind: library ids with the same tile shapes}).

    library maps an id to its drawing, a list of (colour, points). Shapes under 5% of a drawing's tiles,
    such as the pieces cut at its border, don't count. A plain wall has no tiles, so it is always allowed.
    """
    def shapes(polys):
        return tiles.classes([p for _, p in polys], min_share=.05)
    lib = {pid: shapes(polys) for pid, polys in library.items()}
    ok, clash = [], {}
    for kind in NONE_KINDS:
        hits = [] if kind == "plain" else [pid for pid, c in lib.items() if tiles.same_set(shapes(none_polys(kind)), c)]
        if hits:
            clash[kind] = hits
        else:
            ok.append(kind)
    return ok, clash


class Fakes:
    """All drawings sit in graphics memory; batch() returns new fake photos of the patterns asked for.

    Rows 0 to len(ids) - 1 are the patterns. When maps/none.json exists, one row per allowed
    pattern-free wall follows them: their row numbers are none_rows.
    """
    def __init__(self, maps, device="cuda"):
        self.dev = dev = device
        meta = json.load(open(f"{maps}/meta.json")); self.ids = meta["ids"]; n = len(self.ids)
        none = Path(maps, "none.json")
        extra = [none_maps(k) for k in (json.loads(none.read_text())["kinds"] if none.exists() else [])]
        N = n + len(extra); self.none_rows = np.arange(n, N)
        idx, dist = np.load(f"{maps}/idx.npy", mmap_mode="r"), np.load(f"{maps}/dist.npy", mmap_mode="r")
        self.I = torch.empty((N, R, R), dtype=torch.int16, device=dev); self.D = torch.empty((N, R, R), dtype=torch.uint8, device=dev)
        self.room = np.concatenate([np.load(f"{maps}/room.npy")[:n]] + [m["room"][None] for m in extra])
        for i in range(n):
            self.I[i] = torch.from_numpy(np.array(idx[i]).astype(np.int16)).to(dev); self.D[i] = torch.from_numpy(np.array(dist[i])).to(dev)
        for i, m in enumerate(extra, n):
            self.I[i] = torch.from_numpy(m["idx"].astype(np.int16)).to(dev); self.D[i] = torch.from_numpy(m["dist"]).to(dev)
        self.top = self.room.reshape(N, -1).max(1).astype(float); self.tile = np.array(meta["tile"] + [m["tile"] for m in extra], float)
        groups = meta["group"] + [m["group"].tolist() for m in extra]
        t = max(len(g) for g in groups); self.G = torch.zeros((N, t), dtype=torch.uint8, device=dev); self.ng = np.ones(N, int)
        for i, g in enumerate(groups):
            self.G[i, :len(g)] = torch.tensor(g, dtype=torch.uint8, device=dev); self.ng[i] = max(g)
        v, u = torch.meshgrid(torch.arange(SIZE * 2, device=dev, dtype=torch.float32), torch.arange(SIZE * 2, device=dev, dtype=torch.float32), indexing="ij")
        self.uv = torch.stack([u, v, torch.ones_like(u)], -1).view(-1, 3)
        v, u = torch.meshgrid(torch.linspace(-.5, .5, SIZE, device=dev), torch.linspace(-.5, .5, SIZE, device=dev), indexing="ij"); self.x, self.y = u[None, None], v[None, None]
        self.sob = torch.tensor([[-1., 0, 1], [-2, 0, 2], [-1, 0, 1]], device=dev); self.sob = torch.stack([self.sob, self.sob.T])[:, None]

    def palette(self, rng, n):
        k = rng.random()
        if k < .45: base = GLAZE
        elif k < .65: base = STONE
        elif k < .85: base = np.clip(np.array([rng.uniform(.35, .85), rng.uniform(.28, .75), rng.uniform(.18, .62)])[None] * rng.uniform(.7, 1.25, (8, 1)), 0, 1)
        else: base = rng.uniform(.03, .97, (9, 3))
        pick = rng.integers(0, len(base), n)
        if n > 1 and k < .65 and (pick == pick[0]).all(): pick[0] = (pick[0] + 1) % len(base)
        return np.clip(base[pick] + rng.normal(0, .04, (n, 3)), 0, 1)

    @torch.no_grad()
    def batch(self, y, rng, off=frozenset()):
        """Fake photos of rows y. Each effect named in `off` is left out; its random numbers are still drawn,
        so everything else in the photo stays as it would have been."""
        bad = set(off) - set(EFFECTS)
        if bad:
            raise ValueError(f"unknown effect {', '.join(sorted(bad))}: the effects are {', '.join(EFFECTS)}")
        dev = self.dev
        B = len(y); S = SIZE * 2; M = np.empty((B, 3, 3), np.float32); P = np.zeros((B, 256, 3), np.float32)
        for j, i in enumerate(y):
            top, t = self.top[i], self.tile[i]
            w = min(rng.uniform(3.2, 13) * t, R * .9); w = min(w, top * (1.65 if rng.random() < .9 else 2.1))
            ok = np.flatnonzero(self.room[i] >= min(w * .6, top * .97)); k = int(ok[rng.integers(len(ok))]); cy, cx = (k // 160) * 4 + 2, (k % 160) * 4 + 2
            a = rng.uniform(0, 2 * math.pi); c, s = math.cos(a), math.sin(a)
            sq = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]], np.float32) * w / 2
            squeeze, corners = rng.uniform(.7, 1.0), rng.uniform(-.12, .12, (4, 2))
            if "perspective" not in off:  # without it, the frame is a turned square
                sq = sq * np.array([1, squeeze], np.float32) + corners * w
            src = (sq @ np.array([[c, s], [-s, c]], np.float32) + [cx, cy]).astype(np.float32); dst = np.array([[0, 0], [S, 0], [S, S], [0, S]], np.float32)
            if rng.random() < .5: dst = dst[[1, 0, 3, 2]].copy()
            M[j] = cv2.getPerspectiveTransform(dst, src)
            n = self.ng[i]; pal = self.palette(rng, n + 1); P[j, 1:n + 1] = pal[:n]; P[j, 0] = pal[n]
            if rng.random() < .25: a, b = rng.integers(1, n + 1, 2); P[j, a] = P[j, b]
        yy = torch.as_tensor(y, device=dev); r = lambda lo, hi, *s: lo + (hi - lo) * torch.rand((B, *(s or (1, 1, 1))), device=dev); on = lambda p: (torch.rand((B, 1, 1, 1), device=dev) < p).float()
        q = self.uv[None] @ torch.from_numpy(M).to(dev).transpose(1, 2); g = (q[..., :2] / q[..., 2:] / (R - 1) * 2 - 1).view(B, S, S, 2)
        idx = F.grid_sample(self.I[yy].float()[:, None], g, "nearest", align_corners=True).long().view(B, -1, 1)
        dist = F.grid_sample(self.D[yy].float()[:, None], g, "bilinear", align_corners=True) / 8
        col = torch.gather(torch.from_numpy(P).to(dev), 1, self.G[yy].long()[..., None].expand(-1, -1, 3))
        col = col * (1 + torch.randn((B, col.shape[1], 1), device=dev) * r(.01, .13, 1, 1)).clamp(.5, 1.5)  # glaze varies from tile to tile
        img = torch.gather(col, 1, idx.expand(-1, -1, 3)).view(B, S, S, 3).permute(0, 3, 1, 2)
        # joints, or wide bands as in strapwork, with their outlines
        t = torch.as_tensor(self.tile[y], device=dev, dtype=torch.float32).view(B, 1, 1, 1); kind = torch.rand((B, 1, 1, 1), device=dev)
        width = torch.where(kind < .5, r(.4, 1.3), torch.where(kind < .92, r(.03, .095) * t, torch.full_like(t, -9.)))
        joint = torch.where(on(.65) > 0, r(.5, .95), r(.05, .35)) * torch.tensor([1, .97, .9], device=dev).view(1, 3, 1, 1)
        f = (width + .5 - dist).clamp(0, 1); new = img * (1 - f) + joint * f
        if "joints" not in off: img = new
        ed = (1 - (dist - width).abs() / .9).clamp(0, 1) * .7 * (kind >= .5).float() * (kind < .92).float() * on(.6); new = img * (1 - ed * .75)
        if "joints" not in off: img = new
        # relief: one side of each edge lit, the other in shadow
        d = torch.minimum(dist, width.clamp(min=0) + r(1, 3)); gr = F.conv2d(F.pad(d, (1, 1, 1, 1), mode="replicate"), self.sob); a = r(0, 6.28)
        new = img * (1 + (gr[:, :1] * a.cos() + gr[:, 1:] * a.sin()) * r(.02, .10) * on(.5))
        if "relief" not in off: img = new
        img = F.avg_pool2d(img, 2)
        # light across the wall
        a = r(0, 6.28); new = img * (1 + r(0, .8) * (self.x * a.cos() + self.y * a.sin()))
        if "light" not in off: img = new
        # stains
        new = img * (1 + r(0, .16) * F.interpolate(torch.randn((B, 1, 6, 6), device=dev), size=(SIZE, SIZE), mode="bicubic"))
        if "stains" not in off: img = new
        # a shadow across part of the photo
        a = r(0, 6.28); new = img * (1 - on(.25) * r(.2, .6) * torch.sigmoid((self.x * a.cos() + self.y * a.sin() - r(-.4, .4)) * r(8, 80)))
        if "shadow" not in off: img = new
        # another pattern, or a plain strip, at the edge
        a = torch.randint(0, 4, (B, 1, 1, 1), device=dev) * (math.pi / 2) + r(-.1, .1); side = ((self.x * a.cos() + self.y * a.sin()) > r(.22, .5)).float() * on(.35)
        new = img * (1 - side) + side * torch.where(on(.5) > 0, img.roll(1, 0), r(.05, .95, 3, 1, 1).expand_as(img))
        if "edge" not in off: img = new
        # the camera's exposure, white balance and gamma
        new = (img * r(.65, 1.35) + r(-.05, .1)) * torch.cat([r(.88, 1.12), torch.ones((B, 1, 1, 1), device=dev), r(.82, 1.12)], 1)
        new = new.clamp(0, 1.2) ** r(.75, 1.35)
        if "colour" not in off: img = new
        # blur, then noise
        sg = (r(.3, 1.5) * on(.65)).clamp(min=.05).view(B, 1); k = torch.arange(-4, 5, device=dev, dtype=torch.float32)[None]; k = torch.exp(-k ** 2 / (2 * sg ** 2)); k = (k / k.sum(1, keepdim=True)).repeat_interleave(3, 0)
        z = img.reshape(1, B * 3, SIZE, SIZE); z = F.conv2d(F.pad(z, (4, 4, 0, 0), mode="replicate"), k.view(B * 3, 1, 1, 9), groups=B * 3); z = F.conv2d(F.pad(z, (0, 0, 4, 4), mode="replicate"), k.view(B * 3, 1, 9, 1), groups=B * 3)
        if "blur" not in off: img = z.view(B, 3, SIZE, SIZE)
        new = img + torch.randn_like(img) * r(.004, .05)
        if "blur" not in off: img = new
        # some photos in grey
        gray = on(.15); new = img * (1 - gray) + img.mean(1, keepdim=True) * gray
        if "colour" not in off: img = new
        return img.clamp(0, 1)


def main(argv=None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m khatem.fakes")
    p.add_argument("command", choices=["check-none"])
    p.parse_args(argv)
    library, unread = {}, []
    for pid in catalogue.mediterranean_ids():
        try:
            library[pid] = tiles.read_pdf(catalogue.drawing(pid))[0]
        except Exception:  # no drawing, or one that fails to read: it isn't trained on either
            unread.append(pid)
    ok, clash = check_none(library)
    out = Path(paths.MAPS); out.mkdir(parents=True, exist_ok=True)
    (out / "none.json").write_text(json.dumps({"kinds": ok, "clashes": clash}, indent=1), encoding="utf-8")
    print(f"pattern-free walls: {', '.join(ok)}")
    for kind, ids in clash.items():
        print(f"  left out {kind}: same tile shapes as {', '.join(ids)}")
    print(f"checked against {len(library)} drawings" + (f"; {len(unread)} could not be read: {', '.join(unread[:10])}" if unread else ""))


if __name__ == "__main__":
    main()
