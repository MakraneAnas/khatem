"""A fresh copy has no catalogue, no first network and maybe no graphics card. The tests that need one are skipped, and say so."""
import pytest
import torch
from khatem import paths

NEEDS = {
    "catalogue": ("the catalogue's drawings, research/catalogue.zip", lambda: (paths.RESEARCH / "catalogue.zip").exists() or paths.CATALOGUE.exists()),
    "network": ("the research's first network, research/model/ident.pt", lambda: (paths.RESEARCH / "model/ident.pt").exists()),
    "gpu": ("an NVIDIA graphics card", torch.cuda.is_available),
}


def pytest_collection_modifyitems(items):
    for mark, (what, there) in NEEDS.items():
        if not there():
            for item in items:
                if item.get_closest_marker(mark):
                    item.add_marker(pytest.mark.skip(reason=f"needs {what}"))
