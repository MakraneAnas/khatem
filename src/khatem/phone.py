"""What the app does on a phone, done in Python: the crop recipe, the network as an 8-bit ONNX file, and a scorer
that reads only the files the site ships. So validation scored through it is the app's own score.

    python -m khatem.phone export --run runs/long-3h   the network and its settings, in site/public/model
    python -m khatem.phone samples                     the home page's photos and their credits, in site/public/samples
    python -m khatem.phone fixture                     the numbers the site's tests compare with, kept in git

The drawings the network learned from: Tiling Database, Brian Wichmann, MIT Libraries and Aga Khan Documentation
Center, CC BY-NC-SA 2.0. The exported network is shared under the same terms.
"""
import argparse
import gzip
import hashlib
import json
import math
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Callable

import cv2
import numpy as np
from PIL import Image, ImageOps

from khatem import crops, evaluate, library, net, paths
from khatem.photos import frame
from khatem.photos.load import load_photo

# sizes, most, least: the crops (see crops.boxes). input: a crop's side for the network. longest: the frame's longer
# side before it is cut. keep: the photo's longer side when it is opened. batch: crops looked at together.
RECIPE = {"sizes": list(crops.SIZES), "most": 3, "least": 70, "input": 160, "longest": 800, "keep": 4096, "batch": 16}
LICENCE = "https://creativecommons.org/licenses/by-nc-sa/2.0/"
CHECKS = 16   # made images the browser answers before it trusts its graphics chip
# The home page's photos, all from the validation side: three Khatem gets right, one it gets wrong, and one whose
# pattern the library doesn't have. With each, what tells it from another photo of the same building.
SAMPLES = {"3cf9d1758349#0": "a pillar", "8c865514d9ba#0": "", "3a07adbf7dc9#0": "", "3f459d906c09#0": "a doorway", "dcd141132618#0": ""}


def view(img: np.ndarray, corners, longest: int = RECIPE["longest"]) -> np.ndarray:
    """The frame of a photo as the network sees it: the photo is shrunk first, so that the frame's longer side is at
    most `longest`, then the frame is straightened. Without corners, the whole photo, shrunk."""
    h, w = img.shape[:2]
    side = max(frame.measure(corners, w, h) if corners else (w, h))
    if side > longest:
        f = longest / side
        img = cv2.resize(img, (max(1, round(w * f)), max(1, round(h * f))), interpolation=cv2.INTER_AREA)
    return frame.patch(img, corners)


def made(w: int, h: int, n: int = 0) -> np.ndarray:
    """A test image that TypeScript can make too: slanted ramps, one per colour, over a checkerboard of 16 px."""
    y, x = np.mgrid[0:h, 0:w]
    return np.stack([(3 * x + 5 * y + 80 * c + 60 * (((x >> 4) + (y >> 4)) & 1) + 17 * n) % 256 for c in range(3)], 2).astype(np.uint8)


def to_onnx(model) -> bytes:
    """The network as an ONNX file: "crops" (n, 3, 160, 160) in 0..1 gives "logits". Its large weights are kept in
    8 bits, with one scale per output channel, and the file turns them back into numbers when it is loaded."""
    import onnx
    import torch
    from onnx import helper, numpy_helper
    with tempfile.TemporaryDirectory() as folder:
        f = Path(folder) / "network.onnx"
        torch.onnx.export(model, (torch.rand(2, 3, 160, 160),), str(f), input_names=["crops"], output_names=["logits"],
                          dynamic_shapes={"x": {0: torch.export.Dim("n", min=1, max=256)}}, dynamo=True,
                          external_data=False, opset_version=20, verbose=False)
        m = onnx.load(f)
    kept, nodes = [], []
    for t in m.graph.initializer:
        a = numpy_helper.to_array(t)
        if a.dtype != np.float32 or a.ndim < 2 or a.size < 1000:
            kept.append(t); continue
        s = np.abs(a).reshape(len(a), -1).max(1) / 127
        s[s == 0] = 1
        q = np.clip(np.round(a / s.reshape((-1,) + (1,) * (a.ndim - 1))), -127, 127).astype(np.int8)
        kept += [numpy_helper.from_array(q, t.name + "_8"), numpy_helper.from_array(s.astype(np.float32), t.name + "_scale")]
        nodes.append(helper.make_node("DequantizeLinear", [t.name + "_8", t.name + "_scale"], [t.name], axis=0))
    nodes += list(m.graph.node)
    del m.graph.initializer[:], m.graph.node[:]
    m.graph.initializer.extend(kept); m.graph.node.extend(nodes)
    for part in (m.graph, *m.graph.node, *m.graph.value_info, *m.graph.input, *m.graph.output):
        part.ClearField("metadata_props")   # PyTorch's notes: they name the folders of this computer
    onnx.checker.check_model(m)
    return m.SerializeToString()


def session(data: bytes):
    """An ONNX Runtime session on the processor."""
    import onnxruntime as ort
    o = ort.SessionOptions()
    o.log_severity_level = 3
    return ort.InferenceSession(data, o, providers=["CPUExecutionProvider"])


def _input(X: np.ndarray) -> np.ndarray:
    """(n, 160, 160, 3) bytes as the network takes them."""
    return X.transpose(0, 3, 1, 2).astype(np.float32) / 255


def _log_softmax(z: np.ndarray) -> np.ndarray:
    z = z.astype(np.float64) - z.max(1, keepdims=True)
    return z - np.log(np.exp(z).sum(1, keepdims=True))


def exported(folder: Path | None = None) -> dict:
    """model.json: the settings the site runs with."""
    f = Path(folder or paths.MODEL) / "model.json"
    if not f.exists():
        raise ValueError(f"there is no {f}: run python -m khatem.phone export --run runs/<name>")
    return json.loads(f.read_text(encoding="utf-8"))


def scorer(folder: Path | None = None) -> tuple[Callable, list[str], Callable]:
    """What the app does, from its own files: `look(item)` is a photo set item as the app sees it, and `score(view)`
    the log-probabilities of the view's crops, one column per pattern id."""
    folder = Path(folder or paths.MODEL)
    m = exported(folder)
    r, s = m["recipe"], session(gzip.decompress((folder / m["file"]).read_bytes()))

    def cut(v: np.ndarray) -> np.ndarray:
        return _input(crops.crops(v, r["input"], r["sizes"], r["most"], r["least"])[0])

    def score(v: np.ndarray) -> np.ndarray:
        return _log_softmax(s.run(None, {"crops": cut(v)})[0])

    def look(item: dict) -> np.ndarray:
        return view(load_photo(paths.PHOTOS / item["file"], longest=r["keep"]), item.get("corners"), r["longest"])
    return score, m["ids"], look


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, path)


def _first(s: np.ndarray, k: int = 5) -> list[int]:
    return np.argsort(-s, kind="stable")[:k].tolist()


def export(run: Path) -> dict:
    """Write the site's network file and its settings into paths.MODEL, score validation through them to set the
    "not sure" threshold, and write Python's answers for the browser check, runs/phone/check.json."""
    run, out = Path(run), paths.MODEL
    report = paths.RUNS / "eval" / f"{run.name}-validation.json"
    if not report.exists():
        raise ValueError(f"there is no {report}: score the run on the validation side first")
    rule = json.loads(report.read_text(encoding="utf-8"))["rule"]
    if rule[0] != "sharp":
        raise ValueError(f"the site votes with a \"sharp\" rule only, and {run.name} uses {rule}")
    model, ids = net.load(run / "ident.pt", device="cpu")
    data = to_onnx(model)
    packed = gzip.compress(data, 9, mtime=0)
    name = f"khatem-{hashlib.sha256(packed).hexdigest()[:8]}.bin"
    out.mkdir(parents=True, exist_ok=True)
    (out / name).write_bytes(packed)
    z = session(data).run(None, {"crops": _input(np.stack([made(160, 160, n) for n in range(CHECKS)]))})[0]
    m = {"file": name, "bytes": len(packed), "run": run.name, "ids": ids, "recipe": RECIPE, "rule": rule, "threshold": None,
         "check": {"best": z.argmax(1).tolist(), "logit": [round(float(v), 4) for v in z.max(1)]},
         "credit": library.CREDIT, "licence": LICENCE}
    _write(out / "model.json", m)
    t = evaluate.run("phone", "validation", rule=tuple(rule))["not_sure"]["threshold"]
    m["threshold"] = 0 if t == -math.inf else t   # never "not sure", in numbers a browser can read
    _write(out / "model.json", m)
    for old in out.glob("khatem-*.bin"):
        if old.name != name:
            old.unlink()
    print(f"{out / name}: {len(packed) / 1e6:.1f} MB, threshold {m['threshold']:.4f}")
    _answers(m, model)
    return m


def _answers(m: dict, model) -> None:
    """Python's answer for every validation item, and for one photo saved lying on its side with the tag that says
    so, as phones do. Prints how often the 8-bit file agrees with the network it comes from."""
    import torch
    folder, rule, r = paths.RUNS / "phone", tuple(m["rule"]), m["recipe"]
    every = json.loads((paths.PHOTOS / "photoset.json").read_text(encoding="utf-8"))["items"]
    every = [p for p in every if p["side"] == "validation"]
    framed = next((p for p in every if p.get("corners")), every[0])
    folder.mkdir(parents=True, exist_ok=True)
    with Image.open(paths.PHOTOS / framed["file"]) as im:
        tag = Image.Exif(); tag[274] = 6
        ImageOps.exif_transpose(im).convert("RGB").transpose(Image.Transpose.ROTATE_90).save(folder / "turned.jpg", quality=95, exif=tag)
    score, ids, look = scorer()
    items, first, five = [], 0, 0
    for p in every + [{**framed, "id": "turned", "file": str(folder / "turned.jpg")}]:
        v = look(p)
        s = evaluate.vote(score(v), rule)
        top, best = _first(s), float(s.max())
        items.append({"id": p["id"], "file": "phone/turned.jpg" if p["id"] == "turned" else "photos/" + p["file"],
                      "corners": p.get("corners"), "patterns": p["patterns"], "five": [ids[i] for i in top], "score": best,
                      "sure": best >= m["threshold"]})
        if p["id"] != "turned":
            X = torch.from_numpy(_input(crops.crops(v, r["input"], r["sizes"], r["most"], r["least"])[0]))
            with torch.no_grad():
                full = _first(evaluate.vote(_log_softmax(model(X).numpy()), rule))
            first += full[0] == top[0]; five += set(full) == set(top)
    _write(folder / "check.json", {"items": items})
    print(f"8 bits against the full network, on {len(every)} validation items: the same first on {first}, "
          f"the same first five on {five}")


def licence_url(name: str) -> str:
    """The page of a licence, from its name on Commons, such as "CC BY-SA 3.0 es"."""
    site = "https://creativecommons.org/"
    if name in ("CC0", "Public domain"):
        return site + ("publicdomain/zero/1.0/" if name == "CC0" else "publicdomain/mark/1.0/")
    m = re.fullmatch(r"CC (BY(?:-SA)?) (\d\.\d)(?: (\w\w))?", name)
    if not m:
        raise ValueError(f"no page is known for the licence {name!r}")
    return site + "licenses/" + "".join(f"{x.lower()}/" for x in m.groups() if x)


def samples(out: Path | None = None) -> list[dict]:
    """Copy the home page's photos into `out` as they are, each with a thumbnail, and write samples.json: what the page
    shows with them, their credit included. Prints what the app answers for each."""
    out = Path(out or paths.SAMPLES)
    every = {p["id"]: p for p in json.loads((paths.PHOTOS / "photoset.json").read_text(encoding="utf-8"))["items"]}
    chosen = [every[i] for i in SAMPLES]
    for p in chosen:
        if p["side"] != "validation":
            raise ValueError(f"{p['id']} is not on the validation side: test photos are scored at milestones only")
    (score, ids, look), m, rows = scorer(), exported(), []
    out.mkdir(parents=True, exist_ok=True)
    for p in chosen:
        photo = paths.PHOTOS / p["file"]
        row = {"file": photo.name, "thumb": f"{photo.stem}-thumb.webp", "place": p["building"] + (f" ({SAMPLES[p['id']]})" if SAMPLES[p["id"]] else ""), "corners": p["corners"],
               "patterns": p["patterns"], "author": re.split(r" >| from ", p["artist"])[0],   # Flickr adds a slogan and a town
               "licence": p["licence"], "licence_url": licence_url(p["licence"]), "page": p["page"]}
        shutil.copyfile(photo, out / row["file"])
        with Image.open(photo) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            f = min(1, 320 / min(im.size))
            im.resize((round(im.width * f), round(im.height * f)), Image.Resampling.LANCZOS).save(out / row["thumb"], quality=80)
        rows.append(row)
        s = evaluate.vote(score(look(p)), tuple(m["rule"]))
        right = [ids.index(x) for x in p["patterns"] if x in ids]
        place = evaluate.rank(s, right) if right else 0
        print(f"{p['id']}, {p['building']}: {'right' if place == 1 else f'wrong, the right pattern is number {place}' if place else 'not in the library'}; "
              f"its first has {s.max() / s.sum():.0%} of the votes, {'sure' if s.max() >= m['threshold'] else 'not sure'}")
    _write(out / "samples.json", rows)
    keep = {r[k] for r in rows for k in ("file", "thumb")}
    for old in out.iterdir():   # photos of an earlier choice don't stay on the site
        if re.fullmatch(r"[0-9a-f]{12}(-thumb\.webp|\.(jpg|png))", old.name) and old.name not in keep:
            old.unlink()
    return rows


def fixture() -> dict:
    """What Python makes of a made photo: the site's tests hold the TypeScript recipe to these numbers."""
    w, h, corners = 900, 700, [[.21, .14], [.86, .2], [.8, .88], [.16, .75]]
    photo = made(w, h)
    spread = lambda n: np.linspace(0, n - 1, 8).astype(int).tolist()

    def at(img: np.ndarray) -> list[list[int]]:   # 64 samples over the picture, its edges included
        return [[x, y, *img[y, x].tolist()] for y in spread(img.shape[0]) for x in spread(img.shape[1])]

    def seen(c, longest: int = 300) -> dict:
        v = view(photo, c, longest)
        return {"corners": c, "longest": longest, "width": v.shape[1], "height": v.shape[0], "at": at(v)}

    logits = np.random.default_rng(0).normal(0, 3, (5, 8)).round(3)
    return {
        "photo": [w, h], "corners": corners, "shuffled": [corners[i] for i in (2, 0, 3, 1)], "recipe": RECIPE,
        # one photo size as it is, one whose frame is enlarged, one whose frame is brought down
        "shapes": [{"w": a, "h": b, "shape": frame.shape(corners, a, b)} for a, b in ((w, h), (240, 180), (4000, 3000))],
        # a frame, a small one at the photo's edges, and the whole photo
        "views": [seen(corners), seen([[.6, .55], [1, .5], [.98, 1], [.64, .97]], 200), seen(None)],
        # 800 x 800 and 280 x 160 hold counts that fall on a half, which Python rounds to the even number
        "boxes": [{"w": a, "h": b, "boxes": crops.boxes(a, b, RECIPE["sizes"], RECIPE["most"], RECIPE["least"])}
                  for a, b in ((1066, 800), (800, 800), (900, 160), (517, 333), (280, 160))],
        "cuts": [{"box": box, "at": at(crops.cut(photo, box))} for box in ((60, 40, 115), (333, 210, 160), (371, 97, 520))],
        "vote": {"logits": logits.tolist(), "score": evaluate.vote(_log_softmax(logits), ("sharp", 3)).round(9).tolist()},
    }


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m khatem.phone")
    sub = p.add_subparsers(dest="command", required=True)
    e = sub.add_parser("export", help="the network and its settings, in site/public/model")
    e.add_argument("--run", required=True, help="a run's folder, such as runs/long-3h")
    sub.add_parser("samples", help="the home page's photos and their credits, in site/public/samples")
    sub.add_parser("fixture", help="the numbers the site's tests compare with, in site/src/phone.fixture.json")
    a = p.parse_args(argv)
    try:
        if a.command == "fixture":
            _write(paths.ROOT / "site/src/phone.fixture.json", fixture())
        elif a.command == "samples":
            samples()
        else:
            export(Path(a.run))
            print(evaluate.table([paths.RUNS / "eval/phone-validation.json"]))
    except ValueError as err:
        raise SystemExit(str(err))


if __name__ == "__main__":
    main()
