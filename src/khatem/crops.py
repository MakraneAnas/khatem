"""Crops of a photo at several sizes: the crops() of research/scripts/test_real.py, with its numbers as arguments.
The phone cuts fewer than the training side does (see phone.RECIPE)."""
import cv2
import numpy as np

SIZES = (1.0, .8, .62, .48, .37, .28, .21)


def _grid(w: int, h: int, sizes, most: int, least: int) -> list[tuple[int, int, int, float]]:
    m, out = min(w, h), []
    for f in sizes:
        c = int(m * f)
        if c < least: continue
        nx = max(1, min(most, round((w - c) / (c * .5)) + 1)); ny = max(1, min(most, round((h - c) / (c * .5)) + 1))
        out += [(int(x), int(y), c, f) for y in np.linspace(0, h - c, ny).astype(int) for x in np.linspace(0, w - c, nx).astype(int)]
    return out


def boxes(w: int, h: int, sizes=SIZES, most: int = 5, least: int = 70) -> list[tuple[int, int, int]]:
    """Each crop's x, y and side on a w x h photo: squares of several sizes (fractions of the photo's short side),
    spread over it, at most `most` of a size along a side, and none under `least` px."""
    return [(x, y, c) for x, y, c, _ in _grid(w, h, sizes, most, least)]


def cut(img: np.ndarray, box: tuple[int, int, int], size: int = 160) -> np.ndarray:
    """One square of the photo, resized to `size` px wide."""
    x, y, c = box
    return cv2.resize(img[y:y + c, x:x + c], (size, size), interpolation=cv2.INTER_AREA if c > size else cv2.INTER_CUBIC)


def crops(img: np.ndarray, size: int = 160, sizes=SIZES, most: int = 5, least: int = 70) -> tuple[np.ndarray, np.ndarray]:
    """The photo's squares (see `boxes`), each `size` px wide, and each one's size fraction."""
    grid = _grid(img.shape[1], img.shape[0], sizes, most, least)
    return np.stack([cut(img, (x, y, c), size) for x, y, c, _ in grid]), np.array([f for *_, f in grid])
