"""Honest scores on real photos: crop votes, ranks, bootstrap intervals and reports.

An item is a frame on a photo, scored on its straightened patch, or item 0 the whole photo.
The vote rule, the "not sure" threshold and any choice between runs use validation items only.
Test items are scored only at milestones.
"""
import argparse
import glob
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import numpy as np

from khatem import crops, net, paths
from khatem.photos import frame, split
from khatem.photos.load import load_photo

Scorer = Callable[[np.ndarray], np.ndarray]
RULES = ([("mean", 0)] + [("top", k) for k in (1, 3, 5, 10, 20, 40)] + [("logtop", k) for k in (3, 5, 10, 20)]
         + [("max", k) for k in (1, 2, 3, 5)] + [("sharp", k) for k in (1, 2, 3)])
SIDES = ("validation", "test")
OTHER = ("not_in_library", "no_pattern")   # items with no library pattern


def network_scorer(path: Path, device: str = "cuda") -> tuple[Scorer, list[str]]:
    import torch
    model, ids = net.load(Path(path), device=device)

    @torch.no_grad()
    def score(img: np.ndarray) -> np.ndarray:
        X, out = crops.crops(img)[0], []
        for i in range(0, len(X), 128):
            x = torch.from_numpy(X[i:i + 128]).to(device).permute(0, 3, 1, 2).float() / 255
            with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=str(device).startswith("cuda")):
                logits = model(x)
            out.append(torch.log_softmax(logits.float(), dim=1).cpu().numpy())
        return np.concatenate(out)
    return score, ids


def vote(lp: np.ndarray, rule: tuple[str, int]) -> np.ndarray:
    """The score() of research/scripts/test_real.py: one score per pattern from the crops' log-probabilities.
    "sharp" was a sum there. Here it is a mean, which ranks the same but doesn't grow with the number of crops,
    so one "not sure" threshold serves small and large photos."""
    kind, k = rule; p = np.exp(lp); conf = p.max(1)
    if kind == "mean": return p.mean(0)
    if kind == "top":  # average the surest crops
        j = np.argsort(-conf)[:k]; return p[j].mean(0)
    if kind == "logtop":
        j = np.argsort(-conf)[:k]; return lp[j].clip(-12).mean(0)
    if kind == "max": return np.sort(p, 0)[-k:].mean(0)
    if kind == "sharp": return (p * conf[:, None] ** k).mean(0)
    raise ValueError(f"unknown rule {rule!r}")


def rank(s: np.ndarray, truth: list[int]) -> int:
    """1 plus the number of patterns scored strictly higher, for the best-placed true pattern."""
    return int(min((s > s[i]).sum() for i in truth)) + 1


def topk(ranks: list[int], ks=(1, 5, 20), n_boot: int = 2000, seed: int = 0) -> dict:
    r = np.asarray(ranks)
    n = len(r)
    boot = r[np.random.default_rng(seed).integers(0, n, (n_boot, n))] if n else None
    out = {}
    for k in ks:
        if not n:
            out[str(k)] = {"hits": 0, "n": 0, "rate": None, "lo": None, "hi": None}
            continue
        hits, b = int((r <= k).sum()), (boot <= k).mean(1)
        out[str(k)] = {"hits": hits, "n": n, "rate": hits / n,
                       "lo": float(np.percentile(b, 2.5)), "hi": float(np.percentile(b, 97.5))}
    return out


def share(flags: list[bool], n_boot: int = 2000, seed: int = 0) -> dict:
    """The share of true flags, with a 95% bootstrap interval, under the keys topk uses."""
    f = np.asarray(flags, bool)
    n = len(f)
    if not n:
        return {"hits": 0, "n": 0, "rate": None, "lo": None, "hi": None}
    b = f[np.random.default_rng(seed).integers(0, n, (n_boot, n))].mean(1)
    return {"hits": int(f.sum()), "n": n, "rate": int(f.sum()) / n,
            "lo": float(np.percentile(b, 2.5)), "hi": float(np.percentile(b, 97.5))}


def choose_threshold(lib: list[float], other: list[float]) -> float:
    """The score under which an answer becomes "not sure". It maximises the mean of two shares: library items
    scoring at or above it (answered) and other items scoring below it (not sure). The candidates are every
    observed score and -inf, never "not sure"; on a tie the lowest wins. With no other item, -inf."""
    if not len(other):
        return -math.inf
    a, o = np.asarray(lib, float), np.asarray(other, float)
    return max(sorted({-math.inf, *a.tolist(), *o.tolist()}), key=lambda t: ((a >= t).mean() + (o < t).mean()) / 2)


def choose_rule(lps: dict[str, np.ndarray], truth: dict[str, list[int]]) -> tuple[str, int]:
    """The rule with the best mean reciprocal rank (the first such rule on a tie)."""
    return max(RULES, key=lambda rule: np.mean([1 / rank(vote(lps[k], rule), truth[k]) for k in lps]))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def run(model: str, side: str, milestone: str | None = None, name: str | None = None,
        rule: tuple[str, int] | None = None) -> dict:
    """Scores the side's items and writes runs/eval/<name>-<side>.json. A given rule is used instead of choosing one,
    on validation only: the test reuses the validation rule."""
    if side not in SIDES:
        raise ValueError(f"the side is {side!r}: it must be one of {', '.join(SIDES)}")
    if side == "test" and rule is not None:
        raise ValueError("a rule is given on validation only: the test reuses the validation rule")
    if side == "test" and not milestone:
        raise ValueError("test items are scored only at milestones")
    name = name or (model if model in ("dinov2", "phone") else Path(model).parent.name)
    folder = paths.RUNS / "eval"
    threshold = None
    if side == "test":
        val = folder / f"{name}-validation.json"
        if not val.exists():
            raise ValueError(f"there is no validation report for {name!r}: run it on the validation side first")
        before = json.loads(val.read_text(encoding="utf-8"))
        rule = tuple(before["rule"])
        if "not_sure" in before:   # a week 1 report has none, and then neither has the test
            threshold = before["not_sure"]["threshold"]
    every = json.loads((paths.PHOTOS / "photoset.json").read_text(encoding="utf-8"))["items"]
    items = [p for p in every if p["status"] == "library" and p["side"] == side]
    if not items:
        raise ValueError(f"photoset.json has no library items on the {side} side")
    split.fix_sides(every, paths.PHOTOS / "sides.json")   # from the first score on, no item changes side
    look = lambda p: frame.patch(load_photo(paths.PHOTOS / p["file"]), p.get("corners"))
    if model == "dinov2":
        from khatem import baseline
        scorer, ids = baseline.scorer()
    elif model == "phone":   # what the app does, through the app's own files
        from khatem import phone
        scorer, ids, look = phone.scorer()
        rule = rule or phone.exported()["rule"]
    else:
        scorer, ids = network_scorer(Path(model))
    pos = {p: i for i, p in enumerate(ids)}
    lps, truth, kept, missing = {}, {}, [], []
    for p in items:
        t = [pos[x] for x in p["patterns"] if x in pos]
        if not t:
            missing.append(p["id"]); continue
        lps[p["id"]] = scorer(look(p))
        truth[p["id"]] = t
        kept.append(p)
    rule = tuple(rule) if rule else choose_rule(lps, truth)
    rows = []
    for p in kept:
        s = vote(lps[p["id"]], rule)
        rows.append({"id": p["id"], "material": p["material"], "rank": rank(s, truth[p["id"]]),
                     "guesses": [ids[i] for i in np.argsort(-s, kind="stable")[:5]]})
    report = {"model": str(model), "name": name, "side": side, "milestone": milestone, "rule": list(rule), "n": len(rows),
              "tile": topk([r["rank"] for r in rows if r["material"] == "tile"]),
              "other": topk([r["rank"] for r in rows if r["material"] != "tile"])}
    if side == "validation" or threshold is not None:
        sure = lambda lp: float(vote(lp, rule).max())   # an item's score: its best voted pattern
        lib = [sure(lps[p["id"]]) for p in kept]
        other = [sure(scorer(look(p))) for p in every if p["status"] in OTHER and p["side"] == side]
        threshold = choose_threshold(lib, other) if threshold is None else threshold
        report["not_sure"] = {"threshold": threshold, "library": share([x < threshold for x in lib]),
                              "other": share([x < threshold for x in other])}
    report.update({"not_in_model": missing, "items": rows, "at": _now()})
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"{name}-{side}.json"
    tmp = out.with_name(out.name + ".tmp")
    tmp.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, out)
    if side == "test":
        with open(folder / "test_log.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"name": name, "milestone": milestone, "at": report["at"]}) + "\n")
    return report


def table(reports: list[Path]) -> str:
    def cell(t):
        return "n/a" if t["rate"] is None else f"{t['rate']:.0%} ({t['lo']:.0%} to {t['hi']:.0%})"
    lines = ["| name | side | tile items | right first | in the first five | in the first twenty "
             "| not sure, with a pattern | not sure, without one |",
             "|---|---|---|---|---|---|---|---|"]
    for f in reports:
        r = json.loads(Path(f).read_text(encoding="utf-8"))
        t, ns = r["tile"], r.get("not_sure")
        unsure = f"{cell(ns['library'])} | {cell(ns['other'])}" if ns else "n/a | n/a"
        lines.append(f"| {r['name']} | {r['side']} | {t['1']['n']} | {cell(t['1'])} | {cell(t['5'])} | {cell(t['20'])} "
                     f"| {unsure} |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(prog="python -m khatem.evaluate")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--model", required=True, help="a checkpoint path, dinov2, or phone: the app's own files")
    r.add_argument("--side", required=True, choices=SIDES)
    r.add_argument("--milestone")
    r.add_argument("--name")
    t = sub.add_parser("table")
    t.add_argument("files", nargs="+", help="report files or patterns such as runs/eval/*-validation.json")
    a = ap.parse_args()
    if a.cmd == "run":
        try:
            rep = run(a.model, a.side, a.milestone, a.name)
        except ValueError as e:
            raise SystemExit(str(e))
        print(table([paths.RUNS / "eval" / f"{rep['name']}-{rep['side']}.json"]))
    else:
        print(table(sorted({f for pat in a.files for f in (glob.glob(pat) or [pat])})))


if __name__ == "__main__":
    main()
