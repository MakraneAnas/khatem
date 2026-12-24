import torch
import pytest

from khatem import net, paths


@pytest.mark.network
def test_the_first_network_loads():
    model, ids = net.load(paths.RESEARCH / "model/ident.pt", device="cpu")
    assert len(ids) == 1335
    with torch.no_grad():
        assert model(torch.rand(2, 3, 160, 160)).shape == (2, 1335)


def test_save_then_load(tmp_path):
    model = net.Net(3, pretrained=False).eval()
    net.save(model, ["a", "b", "c"], tmp_path / "ident.pt")
    again, ids = net.load(tmp_path / "ident.pt", device="cpu")
    x = torch.rand(1, 3, 160, 160)
    with torch.no_grad():
        assert ids == ["a", "b", "c"] and torch.allclose(model(x), again(x))


def test_a_saved_network_names_the_source_of_its_patterns(tmp_path):
    net.save(net.Net(2, pretrained=False), ["a", "b"], tmp_path / "ident.pt")
    credit = torch.load(tmp_path / "ident.pt", weights_only=True)["credit"]
    assert "Tiling Database" in credit and "CC BY-NC-SA 2.0" in credit
