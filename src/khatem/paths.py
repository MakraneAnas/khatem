"""Every folder the code uses.

Modules read these as paths.X when they run, never with "from khatem.paths import X",
so a test can point one somewhere else with monkeypatch.setattr(paths, "X", ...).
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESEARCH = ROOT / "research"
DATA = ROOT / "data"
CATALOGUE = DATA / "catalogue"
MAPS = DATA / "maps"
LIBRARY = DATA / "library"
PHOTOS = DATA / "photos"
RUNS = ROOT / "runs"
MODEL = ROOT / "site/public/model"
SAMPLES = ROOT / "site/public/samples"
RESULTS = ROOT / "site/public/results"
