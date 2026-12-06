"""Q-network definitions shared by the 1205 V2 and corridor experiments."""

import torch
from torch import nn


class StandardQNet(nn.Module):
    def __init__(self, obs_dim: int = 40, actions: int = 2):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(obs_dim, 160), nn.LayerNorm(160), nn.SiLU(),
            nn.Linear(160, 160), nn.LayerNorm(160), nn.SiLU(),
            nn.Linear(160, actions),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class DuelingQNet(nn.Module):
    def __init__(self, obs_dim: int = 40, actions: int = 2):
        super().__init__()
        self.feat = nn.Sequential(
            nn.Linear(obs_dim, 160), nn.LayerNorm(160), nn.SiLU(),
            nn.Linear(160, 160), nn.LayerNorm(160), nn.SiLU(),
        )
        self.v = nn.Linear(160, 1)
        self.a = nn.Linear(160, actions)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = self.feat(x)
        v = self.v(h)
        a = self.a(h)
        return v + (a - a.mean(dim=-1, keepdim=True))
