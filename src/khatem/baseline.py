"""The off-the-shelf baseline: DINOv2 embeddings of the drawings, crop scores and labelling suggestions.

Labelling never uses Khatem's own network: only this model's suggestions and the library filters.
"""
import argparse
import json
import os
import threading
import time
from typing import Callable

import cv2
import numpy as np

from khatem import catalogue, crops, library, paths, tiles
from khatem.photos.load import load_photo

Embedder = Callable[[np.ndarray], np.ndarray]
SIDE = 224
TEMPERATURE = 0.05
MODEL = "vit_small_patch14_dinov2.lvd142m"
MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)


def _square(a: np.ndarray) -> np.ndarray:
    if a.shape[:2] == (SIDE, SIDE):
        return a
    return cv2.resize(a, (SIDE, SIDE), interpolation=cv2.INTER_AREA if a.shape[0] > SIDE else cv2.INTER_CUBIC)


def dinov2(device: str = "cuda", batch: int = 64) -> Embedder:
    import timm
    import torch
    model = timm.create_model(MODEL, pretrained=True, num_classes=0, img_size=SIDE).eval().to(device)
    mean = torch.tensor(MEAN, device=device).view(1, 3, 1, 1)
    std = torch.tensor(STD, device=device).view(1, 3, 1, 1)

    @torch.no_grad()
    def embed(X: np.ndarray) -> np.ndarray:
        out = []
        for i in range(0, len(X), batch):
            x = torch.from_numpy(np.stack([_square(a) for a in X[i:i + batch]])).to(device)
            x = (x.permute(0, 3, 1, 2).float() / 255 - mean) / std
            with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=device.startswith("cuda")):
                f = model(x)
            out.append(torch.nn.functional.normalize(f.float(), dim=1).cpu().numpy())
        return np.concatenate(out).astype(np.float32)
    return embed


def views(img: np.ndarray) -> np.ndarray:
    """The whole render, its centre at 0.6 of the side and its four corners at 0.5, each at 224 px."""
    h, w = img.shape[:2]
    c6, c5 = int(min(h, w) * .6), int(min(h, w) * .5)
    parts = [img, img[(h - c6) // 2:(h - c6) // 2 + c6, (w - c6) // 2:(w - c6) // 2 + c6]]
    parts += [img[y:y + c5, x:x + c5] for y, x in ((0, 0), (0, w - c5), (h - c5, 0), (h - c5, w - c5))]
    return np.stack([_square(p) for p in parts])


def references(ids: list[str], embed: Embedder) -> np.ndarray:
    refs = []
    for pid in ids:
        v = embed(views(library.render(tiles.read_pdf(catalogue.drawing(pid))[0], 448))).mean(0)
        refs.append(v / np.linalg.norm(v))
    return np.stack(refs).astype(np.float32)


def scores(img: np.ndarray, refs: np.ndarray, embed: Embedder) -> np.ndarray:
    """(n_crops, len(refs)): log-softmax over the patterns of each crop's cosine similarity / 0.05."""
    z = embed(crops.crops(img)[0]) @ refs.T / TEMPERATURE
    z = z - z.max(1, keepdims=True)
    return (z - np.log(np.exp(z).sum(1, keepdims=True))).astype(np.float32)


def suggest(img, refs, embed, ids, k: int = 20) -> list[tuple[str, float]]:
    best = scores(img, refs, embed).max(0)
    return [(ids[i], float(best[i])) for i in np.argsort(-best, kind="stable")[:k]]


def make_suggester(refs: np.ndarray, ids: list[str], make_embed: Callable[[], Embedder], k: int = 20
                   ) -> Callable[[np.ndarray], list[list]]:
    """Suggestions for one framed patch at a time. The model loads on first use, once, and calls never overlap."""
    lock, made = threading.Lock(), []

    def suggest_patch(img: np.ndarray) -> list[list]:
        with lock:
            if not made:
                made.append(make_embed())
            return [[pid, round(s, 4)] for pid, s in suggest(img, refs, made[0], ids, k)]
    return suggest_patch


def patch_suggester(device: str | None = None) -> Callable[[np.ndarray], list[list]]:
    """The labelling page's suggester: DINOv2 against the saved references, on the GPU when there is one."""
    refs = np.load(paths.LIBRARY / "dinov2_refs.npy")
    ids = json.loads((paths.LIBRARY / "dinov2_ids.json").read_text(encoding="utf-8"))

    def make_embed() -> Embedder:
        import torch
        return dinov2(device or ("cuda" if torch.cuda.is_available() else "cpu"))
    return make_suggester(refs, ids, make_embed)


def scorer(device: str = "cuda"):
    refs = np.load(paths.LIBRARY / "dinov2_refs.npy")
    ids = json.loads((paths.LIBRARY / "dinov2_ids.json").read_text(encoding="utf-8"))
    embed = dinov2(device)
    return (lambda img: scores(img, refs, embed)), ids


def _save_json(path, data):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser(prog="python -m khatem.baseline")
    ap.add_argument("what", choices=["refs", "suggest"])
    a = ap.parse_args()
    t = time.time()
    if a.what == "refs":
        ids = catalogue.mediterranean_ids()
        refs = references(ids, dinov2())
        paths.LIBRARY.mkdir(parents=True, exist_ok=True)
        np.save(paths.LIBRARY / "dinov2_refs.npy", refs)
        _save_json(paths.LIBRARY / "dinov2_ids.json", ids)
        print(f"references {refs.shape} in {time.time() - t:.0f} s")
        return
    refs = np.load(paths.LIBRARY / "dinov2_refs.npy")
    ids = json.loads((paths.LIBRARY / "dinov2_ids.json").read_text(encoding="utf-8"))
    embed = dinov2()
    rows = [json.loads(l) for l in (paths.PHOTOS / "candidates.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    out = {}
    for r in rows:
        f = paths.PHOTOS / "raw" / f"{r['id']}.{'png' if r['mime'] == 'image/png' else 'jpg'}"
        if "duplicate_of" in r or "unusable" in r or not f.exists():
            continue
        out[r["id"]] = [[pid, round(s, 4)] for pid, s in suggest(load_photo(f), refs, embed, ids)]
    _save_json(paths.PHOTOS / "suggestions.json", out)
    print(f"suggestions for {len(out)} photos in {time.time() - t:.0f} s")


if __name__ == "__main__":
    main()
