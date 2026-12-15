import json
import pytest
from khatem import evaluate, paths, study

def test_compare_pairs_the_items():
    full = {"items": [{"id": "a", "rank": 1}, {"id": "b", "rank": 2}, {"id": "c", "rank": 10}]}
    off = {"items": [{"id": "a", "rank": 2}, {"id": "b", "rank": 2}, {"id": "c", "rank": 1}, {"id": "z", "rank": 1}]}
    c = study.compare(full, off)
    assert c["n"] == 3 and abs(c["full_mrr"] - 1.6 / 3) < 1e-9 and abs(c["mrr"] - 2 / 3) < 1e-9
    assert c["lo"] <= c["diff"] <= c["hi"] and c["full_five"] == 2 and c["five"] == 3

def test_finished_runs_are_kept_and_an_unfinished_one_is_trained_again(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "RUNS", tmp_path)
    for name, done in (("study-full", True), ("study-full-seed1", False)):
        (tmp_path / name).mkdir(); (tmp_path / name / "ident.pt").write_bytes(b"x")
        if done: (tmp_path / name / "fake_test.json").write_text('{"top1": 0.5}')
    trained, scored = [], []
    def fake_train(maps, out, minutes, name, seed=0, off=frozenset(), none=0.0, **kw):
        trained.append((name, seed, set(off))); out.mkdir(exist_ok=True)
        (out / "ident.pt").write_bytes(b"x"); (out / "fake_test.json").write_text('{"top1": 0.4}')
    def fake_run(model, side, milestone=None, name=None, rule=None):
        scored.append((name, rule)); return {"rule": ["max", 1], "items": [{"id": "a", "rank": 1}]}
    monkeypatch.setattr(study.train, "train", fake_train); monkeypatch.setattr(study.evaluate, "run", fake_run)
    study.run_all(minutes=1)
    assert trained[0] == ("study-full-seed1", 1, set()) and len(trained) == 10
    assert (tmp_path / "study-full-seed1.unfinished-1/ident.pt").exists()
    assert scored[0] == ("study-full", None) and all(rule == ("max", 1) for _, rule in scored[1:]) and len(scored) == 11
    assert "differ by" in (tmp_path / "study/study.md").read_text(encoding="utf-8")
