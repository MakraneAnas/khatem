import numpy as np
import pytest

from khatem import maps
from khatem.fakes import Fakes


@pytest.mark.gpu
def test_fake_photos(tmp_path):
    maps.build(["data169/P165", "data5/J09A"], tmp_path)
    x = Fakes(tmp_path).batch(np.array([0, 1, 1, 0]), np.random.default_rng(0))
    assert tuple(x.shape) == (4, 3, 160, 160)
    assert 0 <= float(x.min()) and float(x.max()) <= 1
