"""Test on real photos: which known pattern is in this photo?

usage: test_real.py <model folder> <photo folder> <out json>

Many square crops of each photo, at several sizes, each resized to 160 px. Their votes are combined.
How to combine is chosen on a small tuning part (every 5th photo), then measured on the other photos.
"""
import collections, json, math, os, sys
import cv2
import numpy as np
import torch, torch.nn as nn, torch.nn.functional as F, torchvision

MODEL, PHOTOS, OUT = sys.argv[1:4]
SIZE = 160
sys.stdout.reconfigure(encoding="utf-8")


class Net(nn.Module):
    def __init__(self, n):
        super().__init__()
        b = torchvision.models.resnet18(weights=None); b.fc = nn.Identity(); self.b = b
        self.proj = nn.Linear(512, 256, bias=False); self.bn = nn.BatchNorm1d(256)
        self.W = nn.Parameter(torch.randn(n, 256)); self.s = nn.Parameter(torch.tensor(math.log(18.)))
        self.register_buffer("mean", torch.tensor([.485, .456, .406]).view(1, 3, 1, 1)); self.register_buffer("std", torch.tensor([.229, .224, .225]).view(1, 3, 1, 1))

    def embed(self, x):
        x = (x.permute(0, 3, 1, 2).float() / 255 - self.mean) / self.std
        return F.normalize(self.bn(self.proj(self.b(x.contiguous(memory_format=torch.channels_last)))).float(), dim=1)

    def forward(self, x): return self.embed(x) @ F.normalize(self.W, dim=1).T * self.s.exp()


def crops(img):
    """squares of several sizes, spread over the photo"""
    h, w = img.shape[:2]; m = min(h, w); out, size = [], []
    for f in (1.0, .8, .62, .48, .37, .28, .21):
        c = int(m * f)
        if c < 70: continue
        nx = max(1, min(5, round((w - c) / (c * .5)) + 1)); ny = max(1, min(5, round((h - c) / (c * .5)) + 1))
        for y in np.linspace(0, h - c, ny).astype(int):
            for x in np.linspace(0, w - c, nx).astype(int):
                out.append(cv2.resize(img[y:y + c, x:x + c], (SIZE, SIZE), interpolation=cv2.INTER_AREA if c > SIZE else cv2.INTER_CUBIC)); size.append(f)
    return np.stack(out), np.array(size)


def main():
    ck = torch.load(f"{MODEL}/ident.pt", map_location="cpu", weights_only=True); ids = ck["ids"]; N = len(ids); pos = {p: i for i, p in enumerate(ids)}
    net = Net(N); net.load_state_dict(ck["net"]); dev = "cuda" if torch.cuda.is_available() else "cpu"; net.eval().to(dev)
    truth = json.load(open(f"{PHOTOS}/truth.json"))
    R, skipped = {}, []
    with torch.no_grad():
        for name in sorted(truth):
            t = [pos[p] for p in truth[name] if p in pos]
            if not t: skipped.append(name); continue
            img = cv2.cvtColor(cv2.imread(f"{PHOTOS}/{name}"), cv2.COLOR_BGR2RGB)
            X, sz = crops(img); lo = []
            for s in range(0, len(X), 128):
                a = torch.from_numpy(X[s:s + 128]).to(dev)
                with torch.autocast(dev, torch.float16, enabled=dev == "cuda"): o = net(a)
                lo.append(o.float().log_softmax(1).cpu())
            R[name] = (t, torch.cat(lo).numpy(), sz, img.shape[:2])
    names = sorted(R); tune = names[::5]; test = [n for n in names if n not in set(tune)]
    print(f"{len(truth)} photos; {len(skipped)} show a pattern that is not among the {N} learned; tuning on {len(tune)}, testing on {len(test)}")

    def score(lp, how):
        kind, k = how; p = np.exp(lp); conf = p.max(1)
        if kind == "mean": return p.mean(0)
        if kind == "top":  # average the surest crops
            j = np.argsort(-conf)[:k]; return p[j].mean(0)
        if kind == "logtop":
            j = np.argsort(-conf)[:k]; return lp[j].clip(-12).mean(0)
        if kind == "max": return np.sort(p, 0)[-k:].mean(0)
        if kind == "sharp": return (p * conf[:, None] ** k).sum(0)

    def ranks(ns, how):
        out = {}
        for n in ns:
            t, lp, _, _ = R[n]; s = score(lp, how); out[n] = int(min((s > s[i]).sum() for i in t)) + 1
        return out
    hows = [("mean", 0)] + [("top", k) for k in (1, 3, 5, 10, 20, 40)] + [("logtop", k) for k in (3, 5, 10, 20)] + [("max", k) for k in (1, 2, 3, 5)] + [("sharp", k) for k in (1, 2, 3)]
    best = max(hows, key=lambda h: np.mean([1 / r for r in ranks(tune, h).values()]))
    r = ranks(test, best); v = np.array(list(r.values()))
    f = lambda x, k: float(np.mean(np.array(x) <= k))
    print("combination chosen on the tuning photos:", best)
    rng = np.random.default_rng(0)
    for k in (1, 5, 10, 20, 50):
        b = [np.mean(rng.choice(v, len(v)) <= k) for _ in range(2000)]
        print(f"  right in the first {k:3d}: {f(v,k):.3f}   (95% {np.percentile(b,2.5):.2f} to {np.percentile(b,97.5):.2f};  by chance {k/N:.3f})")
    by = collections.defaultdict(list)
    for n, q in r.items(): by[n[:3]].append(q)
    for c, q in by.items(): print(f"  {c}: {len(q):3d} photos, first {f(q,1):.2f}, five {f(q,5):.2f}, twenty {f(q,20):.2f}")
    top = {}
    for n in names:
        s = score(R[n][1], best); j = np.argsort(-s)[:5]; top[n] = dict(truth=[ids[i] for i in R[n][0]], rank=int(min((s > s[i]).sum() for i in R[n][0])) + 1, guess=[ids[i] for i in j], score=[round(float(s[i]), 3) for i in j], part="tune" if n in set(tune) else "test")
    json.dump(dict(N=N, n_test=len(test), n_tune=len(tune), skipped=skipped, how=best, top={str(k): f(v, k) for k in (1, 5, 10, 20, 50)}, by={c: dict(n=len(q), top1=f(q, 1), top5=f(q, 5), top20=f(q, 20)) for c, q in by.items()}, photos=top), open(OUT, "w"), indent=1)


main()
