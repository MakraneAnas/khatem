"""Train the network on fake photos and log the run in MLflow.

    python -m khatem.train --minutes 180 --name long-3h

trains on data/maps into runs/long-3h, at below-normal priority so the laptop stays usable.
The loop is the one of research/scripts/train_fast.py.
"""
import os

os.environ.setdefault("OMP_NUM_THREADS", "2")  # before numpy and torch load: leave the processor free

import argparse
import json
import math
import time
from pathlib import Path

import cv2
import mlflow
import numpy as np
import torch
import torch.nn.functional as F

from khatem import net as nets
from khatem import paths
from khatem.fakes import SIZE, Fakes

BATCH, WARMUP = 128, 300
LR_BACKBONE, LR_HEAD, WEIGHT_DECAY, LABEL_SMOOTHING = 6e-4, 3e-3, 0.02, 0.05


def gentle() -> None:
    """Below-normal priority, so the laptop stays responsive (Windows only)."""
    if os.name == "nt":
        import ctypes
        k = ctypes.WinDLL("kernel32"); k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), 0x00004000)


def tracking() -> None:
    """Point MLflow at runs/mlflow.db, experiment "khatem", with artifacts in runs/artifacts."""
    runs = paths.RUNS.resolve()
    runs.mkdir(parents=True, exist_ok=True)
    mlflow.set_tracking_uri(f"sqlite:///{runs.as_posix()}/mlflow.db")
    if mlflow.get_experiment_by_name("khatem") is None:
        mlflow.create_experiment("khatem", artifact_location=(runs / "artifacts").as_uri())
    mlflow.set_experiment("khatem")


@torch.no_grad()
def fake_test(net: nets.Net, fk: Fakes, batch: int, passes: int = 20, seed: int = 999) -> dict:
    """Every pattern `passes` times on new fake photos: right first, right in the first five, the usual confusions."""
    N = len(fk.ids); k = min(5, N); rng = np.random.default_rng(seed); r1 = r5 = n = 0; wrong = {}; per = np.zeros((N, 2))
    for _ in range(passes):
        order = rng.permutation(N)
        for s in range(0, N, batch):
            y = order[s:s + batch]
            with torch.autocast("cuda", torch.float16):
                o = net(fk.batch(y, rng))
            top = o.topk(k, 1).indices.cpu().numpy(); hit = top == y[:, None]
            r1 += hit[:, 0].sum(); r5 += hit.any(1).sum(); n += len(y)
            for a, b, h in zip(y, top[:, 0], hit[:, 0]):
                per[a] += [h, 1]
                if not h:
                    wrong[(int(a), int(b))] = wrong.get((int(a), int(b)), 0) + 1
    return dict(n=int(n), top1=float(r1 / n), top5=float(r5 / n), per_class=(per[:, 0] / per[:, 1].clip(1)).round(3).tolist(),
                confused=[[fk.ids[a], fk.ids[b], c] for (a, b), c in sorted(wrong.items(), key=lambda t: -t[1])[:80]])


def train(maps: Path, out: Path, minutes: float, name: str, seed: int = 0, batch: int = BATCH) -> Path:
    """Train for `minutes` on fake photos of the drawings in `maps`, as the MLflow run `name`.

    Saves out/ident.pt every two minutes and at the end, then tests on new fake photos and writes
    out/fake_test.json. Returns out/ident.pt. Refuses, before any work, to overwrite a network
    already in `out`.
    """
    out = Path(out); ckpt = out / "ident.pt"
    if ckpt.exists():
        raise FileExistsError(f"{ckpt} already holds a network: pick another name, or move that folder away first")
    gentle(); cv2.setNumThreads(1); out.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(seed); torch.backends.cudnn.benchmark = True
    t0 = time.time(); fk = Fakes(maps, device="cuda"); N = len(fk.ids); rng = np.random.default_rng(seed + 1)
    print(f"{N} drawings in graphics memory ({torch.cuda.memory_allocated() / 1e9:.1f} GB) after {time.time() - t0:.0f} s", flush=True)
    net = nets.Net(N).cuda().to(memory_format=torch.channels_last)
    back = list(net.b.parameters()); head = [net.proj.weight, *net.bn.parameters(), net.W, net.s]; base = [LR_BACKBONE, LR_HEAD]
    opt = torch.optim.AdamW([dict(params=back, lr=base[0]), dict(params=head, lr=base[1])], weight_decay=WEIGHT_DECAY, fused=True)
    sc = torch.amp.GradScaler("cuda")
    tracking()
    with mlflow.start_run(run_name=name):
        mlflow.log_params(dict(minutes=minutes, batch=batch, seed=seed, n_patterns=N, size=SIZE, lr_backbone=LR_BACKBONE,
                               lr_head=LR_HEAD, weight_decay=WEIGHT_DECAY, label_smoothing=LABEL_SMOOTHING))
        t0, seen, step, L, A, log, last = time.time(), 0, 0, [], [], [], time.time()
        total, half, order, pos = minutes * 60, batch // 2, np.empty(0, int), 0
        net.train()
        while (el := time.time() - t0) < total:
            k = min(1, step / WARMUP) * (.5 * (1 + math.cos(math.pi * el / total)) * .99 + .01)
            for g, b in zip(opt.param_groups, base):
                g["lr"] = b * k
            if pos + batch > len(order):  # a fresh permutation, or several when there are fewer patterns than the batch
                order = np.concatenate([rng.permutation(N) for _ in range(-(-batch // N))]); pos = 0
            y = order[pos:pos + batch]; pos += batch
            x = torch.cat([fk.batch(y[:half], rng), fk.batch(y[half:], rng)]); yy = torch.as_tensor(y, device="cuda")
            with torch.autocast("cuda", torch.float16):
                o = net(x)
            loss = F.cross_entropy(o.float(), yy, label_smoothing=LABEL_SMOOTHING)
            opt.zero_grad(set_to_none=True); sc.scale(loss).backward(); sc.step(opt); sc.update()
            step += 1; seen += len(y); L.append(loss.detach()); A.append((o.argmax(1) == yy).float().mean())
            if step % 500 == 0:
                l, r = torch.stack(L).mean().item(), torch.stack(A).mean().item(); log.append([el / 60, seen, l, r]); L, A = [], []
                speed = seen / (time.time() - t0)
                mlflow.log_metrics(dict(loss=l, right=r, images_per_s=speed), step=step)
                print(f"{el / 60:5.1f} min  {speed:5.0f} img/s  seen {seen}  loss {l:.3f}  right {r:.3f}  "
                      f"gpu {torch.cuda.max_memory_allocated() / 1e9:.1f} GB", flush=True)
            if time.time() - last > 120:
                nets.save(net, fk.ids, ckpt); last = time.time()
        nets.save(net, fk.ids, ckpt); net.eval(); mins = (time.time() - t0) / 60
        result = fake_test(net, fk, batch)
        print(f"patterns {N}; trained on {seen} fake photos in {mins:.1f} min\nnew fake photos {result['n']}: "
              f"right first time {result['top1']:.4f}; right in the first five {result['top5']:.4f}; by chance {1 / N:.5f}", flush=True)
        (out / "fake_test.json").write_text(json.dumps(dict(N=N, seen=seen, minutes=mins, **result, log=log)))
        mlflow.log_metrics(dict(fake_top1=result["top1"], fake_top5=result["top5"]))
        mlflow.log_artifact(str(out / "fake_test.json"))
    return ckpt


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Train the network on fake photos of data/maps, logged in MLflow.")
    p.add_argument("--minutes", type=float, required=True, help="training time")
    p.add_argument("--name", required=True, help="run name; the network goes to runs/<name>/ident.pt")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--batch", type=int, default=BATCH)
    a = p.parse_args(argv)
    try:
        train(paths.MAPS, paths.RUNS / a.name, a.minutes, a.name, seed=a.seed, batch=a.batch)
    except FileExistsError as e:
        raise SystemExit(e)


if __name__ == "__main__":
    main()
