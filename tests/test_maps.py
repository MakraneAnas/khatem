import json

import numpy as np
import pytest

from khatem import maps

pytestmark = pytest.mark.catalogue


def test_maps_for_two_drawings(tmp_path):
    meta = maps.build(["data169/P165", "data5/J09A"], tmp_path)
    assert meta["ids"] == ["data169/P165", "data5/J09A"] and meta["skip"] == []
    assert np.load(tmp_path / "idx.npy", mmap_mode="r").shape == (2, 640, 640)
    assert np.load(tmp_path / "room.npy", mmap_mode="r").shape == (2, 160, 160)
    assert json.loads((tmp_path / "meta.json").read_text()) == meta


def test_a_missing_drawing_is_skipped_with_its_reason(tmp_path):
    meta = maps.build(["data5/J09A", "data0/NOPE"], tmp_path)
    assert meta["ids"] == ["data5/J09A"]
    assert meta["skip"] == [["data0/NOPE", "no drawing"]]
