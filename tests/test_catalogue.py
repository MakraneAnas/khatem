import zipfile

import pytest

from khatem import catalogue


def test_zip_slip_is_refused(tmp_path):
    z = tmp_path / "bad.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("tiling/pdf/ok.pdf", b"x")
        f.writestr("../evil.txt", b"x")
    with pytest.raises(ValueError):
        catalogue.unzip(z, tmp_path / "out")
    assert not (tmp_path / "evil.txt").exists() and not (tmp_path / "out").exists()


@pytest.mark.catalogue
def test_the_whole_catalogue_is_there():
    tiling = catalogue.unzip()
    assert len(list((tiling / "pdf").glob("*.pdf"))) == 2937
    assert len(list((tiling / "pages").glob("*.html"))) == 2938


def test_the_1335_mediterranean_patterns():
    ids = catalogue.mediterranean_ids()
    assert len(ids) == 1335 == len(set(ids))
    assert ids[:2] == ["data169/P165", "data5/J09A"]
