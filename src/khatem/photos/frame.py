"""A frame: four corners around one pattern on a photo, straightened upright with its own proportions, the way the
app will see it. A long band of tiles stays a long band: forcing every frame into a square stretched the pattern.

Corners are fractions from 0 to 1 of the upright photo's width and height.
"""
import math
from numbers import Real

import cv2
import numpy as np

MESSAGE = "a frame needs four corners, each with x and y between 0 and 1"
MIN_SIDE, MAX_SIDE = 160, 1600


def _fraction(v) -> bool:
    return isinstance(v, Real) and not isinstance(v, bool) and 0 <= v <= 1


def order(corners) -> list[list[float]]:
    """The four corners clockwise on screen (y grows downwards), from the one with the smallest x + y."""
    if not isinstance(corners, (list, tuple)) or len(corners) != 4 or not all(
            isinstance(c, (list, tuple)) and len(c) == 2 and all(_fraction(v) for v in c) for c in corners):
        raise ValueError(MESSAGE)
    pts = [[float(x), float(y)] for x, y in corners]
    cx, cy = sum(p[0] for p in pts) / 4, sum(p[1] for p in pts) / 4
    pts.sort(key=lambda p: math.atan2(p[1] - cy, p[0] - cx))
    start = min(range(4), key=lambda i: pts[i][0] + pts[i][1])
    return pts[start:] + pts[:start]


def _pixels(corners, w: int, h: int) -> np.ndarray:
    return np.float32([[x * w, y * h] for x, y in order(corners)])


def _sides(p: np.ndarray) -> np.ndarray:
    return np.linalg.norm(np.roll(p, -1, axis=0) - p, axis=1)


def check(corners, w: int, h: int, min_side: int = MIN_SIDE) -> str | None:
    """None when the frame is usable on a w x h photo, else the reason."""
    try:
        p = _pixels(corners, w, h).astype(np.float64)
    except ValueError as e:
        return str(e)
    e = np.roll(p, -1, axis=0) - p
    nxt = np.roll(e, -1, axis=0)
    if not (e[:, 0] * nxt[:, 1] - e[:, 1] * nxt[:, 0] > 0).all():
        return "the frame must be a convex four-sided shape"
    n = round(float(_sides(p).min()))
    if n < min_side:
        return f"the frame is too small: its shortest side is {n} px, at least {min_side}"
    return None


def measure(corners, w: int, h: int) -> tuple[float, float]:
    """The frame's own width and height in pixels on a w x h photo: the means of its opposite sides."""
    s = _sides(_pixels(corners, w, h).astype(np.float64))
    return float(s[0] + s[2]) / 2, float(s[1] + s[3]) / 2


def shape(corners, w: int, h: int, longest: int | None = None) -> tuple[int, int]:
    """What `measure` gives, in whole pixels, scaled whole to fit between MIN_SIDE and MAX_SIDE, or so that the longer
    side is `longest`."""
    fw, fh = measure(corners, w, h)
    if longest:
        f = longest / max(fw, fh)
    elif max(fw, fh) > MAX_SIDE:
        f = MAX_SIDE / max(fw, fh)
    elif min(fw, fh) < MIN_SIDE:
        f = min(MIN_SIDE / min(fw, fh), MAX_SIDE / max(fw, fh))
    else:
        f = 1.0
    return max(1, round(fw * f)), max(1, round(fh * f))


def straighten(img: np.ndarray, corners, size: tuple[int, int] | None = None) -> np.ndarray:
    """The frame of an RGB photo, warped upright into a width x height rectangle: by default its own `shape`."""
    h, w = img.shape[:2]
    W, H = size or shape(corners, w, h)
    rect = np.float32([[0, 0], [W - 1, 0], [W - 1, H - 1], [0, H - 1]])
    M = cv2.getPerspectiveTransform(_pixels(corners, w, h), rect)
    return cv2.warpPerspective(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def patch(img: np.ndarray, corners) -> np.ndarray:
    """The whole photo when there is no frame, else the straightened frame."""
    return img if corners is None else straighten(img, corners)
