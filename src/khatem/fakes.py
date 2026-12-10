"""Fake photos of the drawings, made on the graphics card so the processor stays almost free.

Moved unchanged from research/scripts/train_fast.py, except that the caller now picks the device.
"""
import json
import math

import cv2
import numpy as np
import torch
import torch.nn.functional as F

SIZE, R = 160, 640

GLAZE = np.array([[.86, .84, .76], [.05, .09, .33], [.04, .30, .20], [.78, .50, .10], [.07, .07, .08], [.10, .42, .50], [.48, .16, .08], [.93, .92, .88], [.30, .48, .30]])
STONE = np.array([[.85, .82, .76], [.45, .16, .12], [.14, .14, .15], [.72, .58, .38], [.60, .57, .52], [.35, .38, .33], [.90, .88, .84]])


class Fakes:
    """all drawings sit in graphics memory; batch() returns new fake photos of the patterns asked for"""
    def __init__(self, maps, device="cuda"):
        self.dev = dev = device
        meta = json.load(open(f"{maps}/meta.json")); self.ids = meta["ids"]; n = len(self.ids)
        idx, dist = np.load(f"{maps}/idx.npy", mmap_mode="r"), np.load(f"{maps}/dist.npy", mmap_mode="r")
        self.I = torch.empty((n, R, R), dtype=torch.int16, device=dev); self.D = torch.empty((n, R, R), dtype=torch.uint8, device=dev)
        self.room = np.load(f"{maps}/room.npy")[:n]
        for i in range(n):
            self.I[i] = torch.from_numpy(np.array(idx[i]).astype(np.int16)).to(dev); self.D[i] = torch.from_numpy(np.array(dist[i])).to(dev)
        self.top = self.room.reshape(n, -1).max(1).astype(float); self.tile = np.array(meta["tile"], float)
        t = max(len(g) for g in meta["group"]); self.G = torch.zeros((n, t), dtype=torch.uint8, device=dev); self.ng = np.ones(n, int)
        for i, g in enumerate(meta["group"]):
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
    def batch(self, y, rng):
        dev = self.dev
        B = len(y); S = SIZE * 2; M = np.empty((B, 3, 3), np.float32); P = np.zeros((B, 256, 3), np.float32)
        for j, i in enumerate(y):
            top, t = self.top[i], self.tile[i]
            w = min(rng.uniform(3.2, 13) * t, R * .9); w = min(w, top * (1.65 if rng.random() < .9 else 2.1))
            ok = np.flatnonzero(self.room[i] >= min(w * .6, top * .97)); k = int(ok[rng.integers(len(ok))]); cy, cx = (k // 160) * 4 + 2, (k % 160) * 4 + 2
            a = rng.uniform(0, 2 * math.pi); c, s = math.cos(a), math.sin(a)
            sq = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]], np.float32) * w / 2
            sq = sq * np.array([1, rng.uniform(.7, 1.0)], np.float32) + rng.uniform(-.12, .12, (4, 2)) * w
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
        col = col * (1 + torch.randn((B, col.shape[1], 1), device=dev) * r(.01, .13, 1, 1)).clamp(.5, 1.5)
        img = torch.gather(col, 1, idx.expand(-1, -1, 3)).view(B, S, S, 3).permute(0, 3, 1, 2)
        # joints, or wide bands as in strapwork
        t = torch.as_tensor(self.tile[y], device=dev, dtype=torch.float32).view(B, 1, 1, 1); kind = torch.rand((B, 1, 1, 1), device=dev)
        width = torch.where(kind < .5, r(.4, 1.3), torch.where(kind < .92, r(.03, .095) * t, torch.full_like(t, -9.)))
        joint = torch.where(on(.65) > 0, r(.5, .95), r(.05, .35)) * torch.tensor([1, .97, .9], device=dev).view(1, 3, 1, 1)
        f = (width + .5 - dist).clamp(0, 1); img = img * (1 - f) + joint * f
        ed = (1 - (dist - width).abs() / .9).clamp(0, 1) * .7 * (kind >= .5).float() * (kind < .92).float() * on(.6); img = img * (1 - ed * .75)
        d = torch.minimum(dist, width.clamp(min=0) + r(1, 3)); gr = F.conv2d(F.pad(d, (1, 1, 1, 1), mode="replicate"), self.sob); a = r(0, 6.28)
        img = img * (1 + (gr[:, :1] * a.cos() + gr[:, 1:] * a.sin()) * r(.02, .10) * on(.5))
        img = F.avg_pool2d(img, 2)
        # light, stains, shadow, frame of another pattern, blur, camera
        a = r(0, 6.28); img = img * (1 + r(0, .8) * (self.x * a.cos() + self.y * a.sin()))
        img = img * (1 + r(0, .16) * F.interpolate(torch.randn((B, 1, 6, 6), device=dev), size=(SIZE, SIZE), mode="bicubic"))
        a = r(0, 6.28); img = img * (1 - on(.25) * r(.2, .6) * torch.sigmoid((self.x * a.cos() + self.y * a.sin() - r(-.4, .4)) * r(8, 80)))
        a = torch.randint(0, 4, (B, 1, 1, 1), device=dev) * (math.pi / 2) + r(-.1, .1); side = ((self.x * a.cos() + self.y * a.sin()) > r(.22, .5)).float() * on(.35)
        img = img * (1 - side) + side * torch.where(on(.5) > 0, img.roll(1, 0), r(.05, .95, 3, 1, 1).expand_as(img))
        img = (img * r(.65, 1.35) + r(-.05, .1)) * torch.cat([r(.88, 1.12), torch.ones((B, 1, 1, 1), device=dev), r(.82, 1.12)], 1)
        img = img.clamp(0, 1.2) ** r(.75, 1.35)
        sg = (r(.3, 1.5) * on(.65)).clamp(min=.05).view(B, 1); k = torch.arange(-4, 5, device=dev, dtype=torch.float32)[None]; k = torch.exp(-k ** 2 / (2 * sg ** 2)); k = (k / k.sum(1, keepdim=True)).repeat_interleave(3, 0)
        z = img.reshape(1, B * 3, SIZE, SIZE); z = F.conv2d(F.pad(z, (4, 4, 0, 0), mode="replicate"), k.view(B * 3, 1, 1, 9), groups=B * 3); z = F.conv2d(F.pad(z, (0, 0, 4, 4), mode="replicate"), k.view(B * 3, 1, 9, 1), groups=B * 3); img = z.view(B, 3, SIZE, SIZE)
        img = img + torch.randn_like(img) * r(.004, .05); gray = on(.15); img = img * (1 - gray) + img.mean(1, keepdim=True) * gray
        return img.clamp(0, 1)
