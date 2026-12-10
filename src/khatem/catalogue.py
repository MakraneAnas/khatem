"""The Tiling Database catalogue: unzipping it safely, finding a drawing, and the 1,335 Mediterranean ids."""
import functools
import json
import zipfile
from pathlib import Path, PurePosixPath

from khatem import paths

N_PDF = 2937  # drawings in the catalogue


def _unsafe(name: str) -> bool:
    """True for a member name that could land outside the folder: absolute, a drive, or a '..' part."""
    p = name.replace("\\", "/")
    return PurePosixPath(p).is_absolute() or ":" in p.split("/")[0] or ".." in p.split("/")


def unzip(zip_path: Path | None = None, out: Path | None = None) -> Path:
    """Extract the catalogue once and return its tiling folder.

    Defaults: research/catalogue.zip into data/catalogue. Skips the work when the 2,937 drawings are
    already there. Checks every member name before writing anything, and raises ValueError on an
    absolute name or one with '..'.
    """
    zip_path = Path(zip_path or paths.RESEARCH / "catalogue.zip")
    out = Path(out or paths.CATALOGUE)
    tiling = out / "tiling"
    if sum(1 for _ in (tiling / "pdf").glob("*.pdf")) == N_PDF:
        return tiling
    with zipfile.ZipFile(zip_path) as z:
        bad = [n for n in z.namelist() if _unsafe(n)]
        if bad:
            raise ValueError(f"{zip_path.name} has member names outside its folder: {bad[:3]}")
        z.extractall(out)
    return tiling


@functools.cache
def _tiling(zip_path: Path, out: Path) -> Path:
    return unzip(zip_path, out)


def drawing(pattern_id: str) -> Path:
    """The PDF drawing of one pattern, unzipping the catalogue first if needed.

    Raises FileNotFoundError when the catalogue has no drawing for that id.
    """
    tiling = _tiling(paths.RESEARCH / "catalogue.zip", paths.CATALOGUE)
    pdf = tiling / "pdf" / (pattern_id.replace("/", "__") + ".pdf")
    if not pdf.exists():
        raise FileNotFoundError(f"no drawing for {pattern_id}")
    return pdf


def mediterranean_ids() -> list[str]:
    """The patterns with a usable drawing ("ready": true in research/data/groups.json), in file order."""
    groups = json.loads((paths.RESEARCH / "data" / "groups.json").read_text(encoding="utf-8"))
    return [i for i, g in groups.items() if g.get("ready")]
