"""PettingZoo ParallelEnv for the mobile scenario (phase B): patients moving in the Melbourne CBD (EUA), Edge
servers, Fog nodes and the Cloud, with logical migration of each patient's analysis service.

Action of each agent, every epoch: Discrete(n_targets * 3) = target x migration
    target    0 own device, 1 service host, 2 Cloud (3 = CriticalityAware rule, only with n_targets=4)
    migration 0 keep the host, 1 move the service to the current Edge server, 2 move it to that Edge's Fog node
    With n_normal=2 (needs sim normalOffload=1) the action is Discrete(n_targets * 3 * 2): the last factor says where
    the routine (NORMAL) windows run, 0 own device, 1 service host.
Shared reward:
    r = -( sum_i [L_i^crit / D + alpha * miss_i + eta * L_i^norm / D_norm + beta * mig_i] ) / N
        - delta * backhaul_bytes / B
    With lcap > 0 the latency term of each agent is capped at lcap per critical window (L_i^crit / D <= lcap * n_i),
    so that a few windows stuck in congested queues do not swamp the signal (the miss term still counts them).
    With mix > 0 each agent gets r_i = (1 - mix) * r + mix * (-per_i - delta * backhaul / B), its own share of
    the cost (for training with individual rewards, EPyMARL common_reward=False); mix = 0 is the shared reward.
"""
from __future__ import annotations

import functools

import numpy as np
from gymnasium import spaces
from pettingzoo import ParallelEnv

from .bridge import REPO, SimBridge

DEFAULT_SIM = dict(scenario="mobile", patients=50, fogs=12, load=1.0, anomaly=0.05, devMips=3000,
                   edgeServerMips=6000, fogMips=10000, vehFrac=0.5, mobScale=1.0, stateBytes=2e6,
                   simTime=10000, warmup=1000, epoch=50, deadline=20, drainCap=2000,
                   eua=str(REPO / "dataset" / "edgeResources-melbCBD.csv"))
DEFAULT_REWARD = dict(alpha=1.0, eta=0.1, norm_deadline=20.0, beta=0.5, delta=0.0, bytes_scale=1e6,
                      lcap=0.0, mix=0.0)
N_MIG = 3


def encode(action: int, n_targets: int) -> int:
    """Agent action -> byte understood by RlMobileController (target + 4 * migration + 16 * routine target)."""
    rest = action // n_targets
    return (action % n_targets) + 4 * (rest % N_MIG) + 16 * (rest // N_MIG)


class EhealthMobileEnv(ParallelEnv):
    metadata = {"name": "ehealth_mobile_v0", "render_modes": []}
    OBS_DIM = 20

    def __init__(self, sim: dict | None = None, reward: dict | None = None, n_targets: int = 3, n_normal: int = 1,
                 bridge: SimBridge | None = None, **bridge_kwargs):
        self.sim_args = {**DEFAULT_SIM, **(sim or {})}
        self.rw = {**DEFAULT_REWARD, **(reward or {})}
        self.n_targets = n_targets
        self.n_normal = n_normal
        if n_normal > 1:
            self.sim_args["normalOffload"] = 1
        n = int(self.sim_args["patients"])
        self.possible_agents = [f"patient_{i}" for i in range(n)]
        self.agents: list[str] = []
        self._bridge = bridge or SimBridge(**bridge_kwargs)
        self._last = None
        self._totals = None

    @functools.lru_cache(maxsize=None)
    def observation_space(self, agent):
        return spaces.Box(low=0.0, high=np.inf, shape=(self.OBS_DIM,), dtype=np.float32)

    @functools.lru_cache(maxsize=None)
    def action_space(self, agent):
        return spaces.Discrete(self.n_targets * N_MIG * self.n_normal)

    def state(self) -> np.ndarray:
        m = self._last
        g = np.array([m.glob[1], m.glob[2], m.glob[3] / self.rw["bytes_scale"], m.glob[4] / 1e7, m.glob[5] / 10],
                     dtype=np.float32)
        return np.concatenate([m.obs.ravel(), g]).astype(np.float32)

    def reset(self, seed: int | None = None, options: dict | None = None):
        args = dict(self.sim_args)
        args["seed"] = int(seed) if seed is not None else args.get("seed", 1)
        if options:
            args.update(options)
        self._last = self._bridge.reset(args)
        self.agents = list(self.possible_agents)
        self._totals = np.zeros(9)
        return self._obs(), {a: {} for a in self.agents}

    def step(self, actions: dict):
        act = np.array([encode(int(actions[a]), self.n_targets) for a in self.possible_agents], dtype=np.uint8)
        m = self._bridge.step(act)
        self._last = m
        r, comp = self._reward(m)
        self._totals += comp
        obs = self._obs()
        info = {"components": comp, "time_ms": float(m.glob[0])}
        if m.done:
            info["episode"] = self.episode_summary()
        if self._indiv is not None:
            rewards = {a: float(self._indiv[i]) for i, a in enumerate(self.agents)}
        else:
            rewards = {a: r for a in self.agents}
        terms = {a: m.done for a in self.agents}
        truncs = {a: False for a in self.agents}
        infos = {a: info for a in self.agents}
        if m.done:
            self.agents = []
        return obs, rewards, terms, truncs, infos

    def close(self):
        self._bridge.close()

    def write_csv(self, prefix: str):
        self._bridge.write_csv(prefix)

    def _obs(self):
        return {a: self._last.obs[i] for i, a in enumerate(self.possible_agents)}

    def _reward(self, m):
        a, rw = m.agg, self.rw
        n = a.shape[0]
        D = float(self.sim_args["deadline"])
        lat = a[:, 1] / D
        if rw["lcap"] > 0:
            lat = np.minimum(lat, rw["lcap"] * a[:, 0])
        per = lat + rw["alpha"] * a[:, 2] + rw["eta"] * a[:, 4] / rw["norm_deadline"] + rw["beta"] * a[:, 5]
        bh = rw["delta"] * m.glob[3] / rw["bytes_scale"]
        r = -per.sum() / n - bh
        self._indiv = (1 - rw["mix"]) * r + rw["mix"] * (-per - bh) if rw["mix"] > 0 else None
        comp = np.array([a[:, 0].sum(), a[:, 1].sum(), a[:, 2].sum(), a[:, 3].sum(), a[:, 4].sum(),
                         a[:, 5].sum(), m.glob[3], m.glob[4], m.glob[5]])
        return float(r), comp

    def episode_summary(self) -> dict:
        t = self._totals
        return {
            "critical": int(t[0]),
            "critical_mean_ms": float(t[1] / max(t[0], 1)),
            "deadline_miss_rate": float(t[2] / max(t[0], 1)),
            "normal_mean_ms": float(t[4] / max(t[3], 1)),
            "migrations": int(t[5]),
            "backhaul_MB": float(t[6] / 1e6),
            "migration_MB": float(t[7] / 1e6),
            "handovers": int(t[8]),
        }
