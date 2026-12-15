"""The fake-photo study: which effects of the fake photos help on real photos.

Eleven short runs: the full recipe twice, with seeds 0 and 1, then each of the nine effects left out once.
Each is scored on validation, all with the full run's vote rule, and compared with the full run item by item.
The two full runs give the noise floor: an effect counts only when leaving it out costs more than that.
"""
import argparse
import gc
import json
from pathlib import Path

import numpy as np

from khatem import evaluate, paths, train
from khatem.fakes import EFFECTS

RUNS = [("full", frozenset(), 0), ("full-seed1", frozenset(), 1)] + [(f"no-{e}", frozenset({e}), 0) for e in EFFECTS]


def compare(full: dict, other: dict, n_boot: int = 2000, seed: int = 0) -> dict:
    """The other run against the full one, paired over the items both reports share: their mean reciprocal ranks,
    the difference (other minus full) with a 95% paired bootstrap interval, and the items in the first five."""
    a = {r["id"]: r["rank"] for r in full["items"]}
    b = {r["id"]: r["rank"] for r in other["items"]}
    ids = [i for i in a if i in b]
    ra, rb = np.array([a[i] for i in ids], float), np.array([b[i] for i in ids], float)
    d = 1 / rb - 1 / ra
    boot = d[np.random.default_rng(seed).integers(0, len(d), (n_boot, len(d)))].mean(1)
    return {"n": len(ids), "full_mrr": float((1 / ra).mean()), "mrr": float((1 / rb).mean()), "diff": float(d.mean()),
            "lo": float(np.percentile(boot, 2.5)), "hi": float(np.percentile(boot, 97.5)),
            "full_five": int((ra <= 5).sum()), "five": int((rb <= 5).sum())}


def table(study: dict) -> str:
    """The noise floor, then one row per run."""
    z = study["noise"]
    lines = [f"Two full runs differ by {z['diff']:+.3f} in mean reciprocal rank ({z['lo']:+.3f} to {z['hi']:+.3f}), "
             f"on {z['n']} validation items.", "",
             "| run | effect left out | fake photos right first | validation MRR | in the first five | against the full run |",
             "|---|---|---|---|---|---|"]
    for r in study["runs"]:
        c = r["compare"]
        against = "the reference" if r["name"] == "full" else f"{c['diff']:+.3f} ({c['lo']:+.3f} to {c['hi']:+.3f})"
        lines.append(f"| {r['name']} | {', '.join(r['off']) or 'none'} | {r['fake_top1']:.1%} | {c['mrr']:.3f} "
                     f"| {c['five']} of {c['n']} | {against} |")
    return "\n".join(lines) + "\n"


def _aside(out: Path) -> Path:
    k = 1
    while out.with_name(f"{out.name}.unfinished-{k}").exists():
        k += 1
    return out.rename(out.with_name(f"{out.name}.unfinished-{k}"))


def _free_gpu():
    """Let go of the last run's graphics memory before the next one loads its drawings."""
    gc.collect()
    import torch
    torch.cuda.empty_cache()


def run_all(minutes: float, none: float = 0.25, prefix: str = "study") -> Path:
    """Trains each run into runs/<prefix>-<name> unless its fake_test.json exists. A folder with a network but no
    fake test was cut short: it is moved to <folder>.unfinished-<k> and trained again. Then it scores the full run on
    validation and every other run with the full run's rule, writes runs/<prefix>/study.json and study.md, and
    returns the path of study.md."""
    for name, off, seed in RUNS:
        out = paths.RUNS / f"{prefix}-{name}"
        if (out / "fake_test.json").exists():
            continue
        if (out / "ident.pt").exists():
            print(f"{out.name} was cut short: moved to {_aside(out).name}", flush=True)
        print(f"training {out.name}: {', '.join(sorted(off)) or 'no effect'} left out, seed {seed}", flush=True)
        train.train(paths.MAPS, out, minutes, out.name, seed=seed, off=off, none=none)
        _free_gpu()
    reports, rule = {}, None
    for name, _, _ in RUNS:
        reports[name] = evaluate.run(str(paths.RUNS / f"{prefix}-{name}" / "ident.pt"), "validation",
                                     name=f"{prefix}-{name}", rule=rule)
        rule = rule or tuple(reports[name]["rule"])
    fake = lambda name: json.loads((paths.RUNS / f"{prefix}-{name}" / "fake_test.json").read_text(encoding="utf-8"))
    study = {"minutes": minutes, "none": none, "rule": list(rule), "noise": compare(reports["full"], reports["full-seed1"]),
             "runs": [{"name": name, "off": sorted(off), "seed": seed, "fake_top1": fake(name)["top1"],
                       "compare": compare(reports["full"], reports[name])} for name, off, seed in RUNS]}
    folder = paths.RUNS / prefix
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "study.json").write_text(json.dumps(study, indent=1), encoding="utf-8")
    md = folder / "study.md"
    md.write_text(table(study), encoding="utf-8")
    return md


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="python -m khatem.study", description=__doc__.split("\n")[0])
    p.add_argument("--minutes", type=float, required=True, help="training time of each run")
    p.add_argument("--none", type=float, default=0.25, help="share of each batch given to pattern-free walls")
    p.add_argument("--prefix", default="study", help="the runs go to runs/<prefix>-<name>, the result to runs/<prefix>")
    a = p.parse_args(argv)
    print(run_all(a.minutes, a.none, a.prefix).read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
