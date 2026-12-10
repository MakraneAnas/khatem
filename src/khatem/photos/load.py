"""Any photo file as upright RGB."""
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

MIN_SIDE = 160


class TooSmall(Exception):
    """The photo's short side is under 160 px."""


def load_photo(path: Path, longest: int = 1600) -> np.ndarray:
    """(h, w, 3) uint8 RGB, upright, transparency over white, at most `longest` px on the long side."""
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im)
        if "A" in im.getbands() or "transparency" in im.info:
            im = Image.alpha_composite(Image.new("RGBA", im.size, "white"), im.convert("RGBA"))
        img = np.array(im.convert("RGB"))
    h, w = img.shape[:2]
    if min(h, w) < MIN_SIDE:
        raise TooSmall(f"{Path(path).name} is {w} x {h} px: the short side is under {MIN_SIDE} px")
    if max(h, w) > longest:
        s = longest / max(h, w)
        img = cv2.resize(img, (max(1, round(w * s)), max(1, round(h * s))), interpolation=cv2.INTER_AREA)
    return img
