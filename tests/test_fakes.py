import json
import shutil
from pathlib import Path

import numpy as np
import pytest
import torch

from khatem import catalogue, fakes, maps, tiles
from khatem.fakes import EFFECTS, Fakes

pytestmark = pytest.mark.catalogue

PLAN1 = Path(__file__).parent / "fixtures" / "fakes_plan1.npy"


@pytest.fixture(scope="module")
def two(tmp_path_factory):
    out = tmp_path_factory.mktemp("maps")
    maps.build(["data169/P165", "data5/J09A"], out)
    return out


def shot(fk, off=frozenset(), y=(0, 1, 1, 0)):
    torch.manual_seed(0)
    return fk.batch(np.array(y), np.random.default_rng(0), off=off).cpu().numpy()


@pytest.mark.gpu
def test_fake_photos(tmp_path):
    maps.build(["data169/P165", "data5/J09A"], tmp_path)
    x = Fakes(tmp_path).batch(np.array([0, 1, 1, 0]), np.random.default_rng(0))
    assert tuple(x.shape) == (4, 3, 160, 160)
    assert 0 <= float(x.min()) and float(x.max()) <= 1


@pytest.mark.gpu
def test_with_nothing_off_the_photos_are_the_ones_plan_1_trained_on(two):
    assert np.abs(shot(Fakes(two))[:, :, ::4, ::4] - np.load(PLAN1)).mean() < 1e-3


@pytest.mark.gpu
@pytest.mark.parametrize("effect", EFFECTS)
def test_each_effect_can_be_turned_off(two, effect):
    fk, y = Fakes(two), (0, 1) * 8  # 16 photos: a shadow comes in one photo of four, an edge strip in one of three
    assert np.abs(shot(fk, {effect}, y) - shot(fk, y=y)).mean() > 1e-3


@pytest.mark.gpu
def test_with_every_effect_off_the_tiles_are_flat(two):
    x = shot(Fakes(two), set(EFFECTS))
    assert (np.abs(np.diff(x, axis=3)).max(1) < 1e-4).mean() > .7


def test_an_unknown_effect_is_refused(two):
    with pytest.raises(ValueError, match="glare"):
        Fakes(two, device="cpu").batch(np.array([0]), np.random.default_rng(0), off={"glare"})


def test_a_wall_with_the_shapes_of_a_library_drawing_is_left_out():
    ok, clash = fakes.check_none({"lib/A": fakes.none_polys("square"),
                                  "data169/P165": tiles.read_pdf(catalogue.drawing("data169/P165"))[0]})
    assert "square" not in ok and clash["square"] == ["lib/A"] and {"plain", "brick", "hexagon", "triangle"} <= set(ok)


def test_pattern_free_walls_come_after_the_patterns(two, tmp_path):
    shutil.copytree(two, tmp_path / "m")
    (tmp_path / "m/none.json").write_text(json.dumps({"kinds": ["plain", "brick"]}))
    fk = Fakes(tmp_path / "m", device="cpu")
    assert len(fk.ids) == 2 and fk.none_rows.tolist() == [2, 3]
    assert tuple(fk.batch(np.array([2, 3, 0]), np.random.default_rng(0)).shape) == (3, 3, 160, 160)
