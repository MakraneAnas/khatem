import mlflow
import pytest

from khatem import maps, paths, train


@pytest.mark.gpu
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
