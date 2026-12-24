"""The network: a ResNet-18 turns a 160 px image into 256 numbers, and each pattern has one reference embedding.

Net is moved unchanged from research/scripts/train_fast.py (pre is now called pretrained); save and load are new.
"""
import math
import os
from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as F
import torchvision

from khatem.library import CREDIT


class Net(nn.Module):
    def __init__(self, n: int, pretrained: bool = True):
        super().__init__()
        b = torchvision.models.resnet18(weights="IMAGENET1K_V1" if pretrained else None); b.fc = nn.Identity(); self.b = b
        self.proj = nn.Linear(512, 256, bias=False); self.bn = nn.BatchNorm1d(256)
        self.W = nn.Parameter(torch.randn(n, 256)); self.s = nn.Parameter(torch.tensor(math.log(18.)))
        self.register_buffer("mean", torch.tensor([.485, .456, .406]).view(1, 3, 1, 1)); self.register_buffer("std", torch.tensor([.229, .224, .225]).view(1, 3, 1, 1))

    def embed(self, x: torch.Tensor) -> torch.Tensor:
        """x: float images in 0..1, shape (B, 3, 160, 160); returns (B, 256), L2-normalised"""
        return F.normalize(self.bn(self.proj(self.b(((x - self.mean) / self.std).contiguous(memory_format=torch.channels_last)))).float(), dim=1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """(B, n) logits: cosine similarity with each pattern's reference embedding, times a learned scale"""
        return self.embed(x) @ F.normalize(self.W, dim=1).T * self.s.exp()


def save(net: Net, ids: list[str], path: Path) -> None:
    """Write {"net": the state dict on the processor, "ids": ids, "credit": whose drawings it learned} to a temporary file, then rename it."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    torch.save(dict(net={k: v.cpu() for k, v in net.state_dict().items()}, ids=list(ids), credit=CREDIT), tmp)
    os.replace(tmp, path)


def load(path: Path, device: str = "cuda") -> tuple[Net, list[str]]:
    """A saved network, in eval mode on `device`, with its pattern ids."""
    ck = torch.load(path, map_location="cpu", weights_only=True)
    net = Net(len(ck["ids"]), pretrained=False)
    net.load_state_dict(ck["net"])
    return net.to(device).eval(), list(ck["ids"])
