import json
import math

import mlflow
import pytest
import torch

from khatem import maps, paths, train


@pytest.mark.gpu
@pytest.mark.catalogue
def test_a_short_run_is_saved_and_logged(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "RUNS", tmp_path / "runs")
    maps.build(["data169/P165", "data5/J09A"], tmp_path / "maps")
    ckpt = train.train(tmp_path / "maps", tmp_path / "runs/smoke", minutes=0.2, name="smoke")
    assert ckpt.exists()
    runs = mlflow.search_runs(experiment_names=["khatem"], filter_string="tags.mlflow.runName = 'smoke'")
    assert len(runs) == 1 and "metrics.fake_top1" in runs.columns


def test_an_existing_network_is_never_overwritten(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "RUNS", tmp_path / "runs")
    out = tmp_path / "runs/long-3h"
    out.mkdir(parents=True)
    (out / "ident.pt").write_bytes(b"three hours of training")
    with pytest.raises(FileExistsError):
        train.train(tmp_path / "maps", out, minutes=0.01, name="long-3h")
    assert (out / "ident.pt").read_bytes() == b"three hours of training"


def test_the_pattern_free_loss_is_lowest_for_a_flat_answer():
    assert abs(train.none_loss(torch.zeros(4, 10)).item() - math.log(10)) < 1e-5
    assert train.none_loss(torch.eye(4, 10) * 20).item() > math.log(10) + 5


def test_pattern_free_walls_need_the_check_first(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "RUNS", tmp_path / "runs")
    maps.build(["data169/P165", "data5/J09A"], tmp_path / "maps")
    with pytest.raises(ValueError, match="check-none"):
        train.train(tmp_path / "maps", tmp_path / "runs/n", minutes=0.01, name="n", none=0.25)


@pytest.mark.gpu
@pytest.mark.catalogue
def test_a_short_run_with_pattern_free_walls(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "RUNS", tmp_path / "runs")
    maps.build(["data169/P165", "data5/J09A"], tmp_path / "maps")
    (tmp_path / "maps/none.json").write_text(json.dumps({"kinds": ["plain", "brick"]}))
    train.train(tmp_path / "maps", tmp_path / "runs/ns", minutes=0.2, name="ns", none=0.25, off={"blur"})
    run = mlflow.search_runs(experiment_names=["khatem"], filter_string="tags.mlflow.runName = 'ns'").iloc[0]
    assert run["params.none"] == "0.25" and run["params.off"] == "blur"
    ft = json.loads((tmp_path / "runs/ns/fake_test.json").read_text())
    assert 0 < ft["none_top"] <= 1 and 0 < ft["pattern_top"] <= 1
