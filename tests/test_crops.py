import numpy as np, pytest
from khatem.crops import crops

@pytest.mark.parametrize("h,w,n", [(1000, 1000, 81), (1200, 1600, 95), (1600, 1200, 95), (300, 300, 56), (160, 160, 15)])
def test_crop_counts(h, w, n):
    X, f = crops(np.zeros((h, w, 3), np.uint8))
    assert X.shape == (n, 160, 160, 3) and X.dtype == np.uint8 and len(f) == n
