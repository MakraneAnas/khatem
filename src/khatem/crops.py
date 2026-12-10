"""Crops of a photo at seven sizes: the crops() of research/scripts/test_real.py, unchanged."""
import cv2
import numpy as np

SIZES = (1.0, .8, .62, .48, .37, .28, .21)


def crops(img: np.ndarray, size: int = 160) -> tuple[np.ndarray, np.ndarray]:
    """Squares of several sizes, spread over the photo, and each square's size fraction."""
    h, w = img.shape[:2]; m = min(h, w); out, frac = [], []
    for f in SIZES:
        c = int(m * f)
        if c < 70: continue
        nx = max(1, min(5, round((w - c) / (c * .5)) + 1)); ny = max(1, min(5, round((h - c) / (c * .5)) + 1))
        for y in np.linspace(0, h - c, ny).astype(int):
            for x in np.linspace(0, w - c, nx).astype(int):
                out.append(cv2.resize(img[y:y + c, x:x + c], (size, size), interpolation=cv2.INTER_AREA if c > size else cv2.INTER_CUBIC)); frac.append(f)
    return np.stack(out), np.array(frac)
