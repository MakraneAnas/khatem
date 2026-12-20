import numpy as np, pytest
from khatem.crops import boxes, crops

@pytest.mark.parametrize("h,w,n", [(1000, 1000, 81), (1200, 1600, 95), (1600, 1200, 95), (300, 300, 56), (160, 160, 15)])
def test_crop_counts(h, w, n):
    X, f = crops(np.zeros((h, w, 3), np.uint8))
    assert X.shape == (n, 160, 160, 3) and X.dtype == np.uint8 and len(f) == n

@pytest.mark.parametrize("h,w,most,n", [(800, 1066, 4, 70), (800, 800, 4, 63), (800, 800, 3, 42), (160, 900, 4, 28)])
def test_fewer_crops_per_side(h, w, most, n):
    assert len(boxes(w, h, most=most)) == n == len(crops(np.zeros((h, w, 3), np.uint8), most=most)[0])
