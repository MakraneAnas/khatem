import numpy as np, pytest
from PIL import Image
from khatem.photos.load import load_photo, TooSmall

def test_exif_rotation_is_applied(tmp_path):
    im = Image.new("RGB", (400, 200), "red"); exif = im.getexif(); exif[0x0112] = 6
    im.save(tmp_path / "r.jpg", exif=exif)
    assert load_photo(tmp_path / "r.jpg").shape == (400, 200, 3)

@pytest.mark.parametrize("mode,ext", [("L", "png"), ("RGBA", "png"), ("P", "png"), ("CMYK", "jpg")])
def test_any_mode_becomes_rgb(tmp_path, mode, ext):
    Image.new(mode, (300, 200)).save(tmp_path / f"x.{ext}")
    img = load_photo(tmp_path / f"x.{ext}")
    assert img.shape == (200, 300, 3) and img.dtype == np.uint8

def test_big_photos_are_shrunk(tmp_path):
    Image.new("RGB", (4000, 3000)).save(tmp_path / "b.jpg")
    assert load_photo(tmp_path / "b.jpg").shape == (1200, 1600, 3)

def test_tiny_photos_are_refused(tmp_path):
    Image.new("RGB", (400, 100)).save(tmp_path / "t.png")
    with pytest.raises(TooSmall):
        load_photo(tmp_path / "t.png")
