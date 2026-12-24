import numpy as np
import pytest

from khatem import catalogue, tiles, views

pytestmark = pytest.mark.catalogue


def test_reads_owen_jones_plate_ix_8():
    polys, _ = tiles.read_pdf(catalogue.drawing("data5/J09A"))
    assert len(polys) == 124
    assert len({colour for colour, _ in polys}) == 3
    assert [(c["n"], c["count"]) for c in tiles.classes([p for _, p in polys])] == [(4, 16), (4, 108)]


def test_training_maps_of_that_drawing():
    m = views.build_maps(tiles.read_pdf(catalogue.drawing("data5/J09A"))[0])
    assert m["idx"].shape == (640, 640) and m["idx"].dtype == np.uint16
    assert m["dist"].shape == (640, 640) and m["dist"].dtype == np.uint8
    assert m["room"].shape == (160, 160) and int(m["room"].max()) == 241
    assert m["tile"] == pytest.approx(106.644, abs=1e-3)
