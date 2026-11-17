"""PettingZoo ParallelEnv (Gymnasium spaces) for the hospital ward of the Sensors paper (phase A).

One agent per patient. At every decision epoch (default 50 ms) each agent chooses where the critical analysis
of its gateway runs until the next epoch: 0 = locally on the gateway, 1 = on the hospital Fog node
(2 = the CriticalityAware rule of the Sensors paper, only when n_actions=3; used for baselines).

The reward is shared by all agents (cooperative setting, required by QMIX):
    r = -( sum_i [ L_i^crit / D + alpha * miss_i ] + eta * sum_i L_i^norm / D_norm ) / N - delta * bytes / B
where L^crit and L^norm are the summed end-to-end latencies of the critical and normal tuples completed during
the epoch, miss the critical tuples over the deadline D, and bytes the Edge->Fog traffic of the epoch.
"""
from __future__ import annotations

import functools

import numpy as np
from gymnasium import spaces
from pettingzoo import ParallelEnv

from .bridge import SimBridge

OBS_SCALE = np.array([1.0, 1 / 5, 1 / 20, 1 / 5, 1.0, 1 / 20, 1 / 5, 1 / 20, 1.0, 1.0], dtype=np.float32)

DEFAULT_SIM = dict(patients=50, load=1.0, anomaly=0.05, edgeMips=3000, fogMips=10000, simTime=10000,
                   warmup=1000, epoch=50, deadline=20, drainCap=2000)
DEFAULT_REWARD = dict(alpha=1.0, eta=0.1, norm_deadline=20.0, delta=0.0, bytes_scale=1e6)


class EhealthWardEnv(ParallelEnv):
    metadata = {"name": "ehealth_ward_v0", "render_modes": []}

    def __init__(self, sim: dict | None = None, reward: dict | None = None, n_actions: int = 2,
                 bridge: SimBridge | None = None, **bridge_kwargs):
        self.sim_args = {**DEFAULT_SIM, **(sim or {})}
        self.rw = {**DEFAULT_REWARD, **(reward or {})}
        self.n_actions = n_actions
        n = int(self.sim_args["patients"])
        self.possible_agents = [f"patient_{i}" for i in range(n)]
        self.agents: list[str] = []
        self._bridge = bridge or SimBridge(**bridge_kwargs)
        self._last = None
        self._totals = None

    # -- spaces -------------------------------------------------------------------------------------------------
    @functools.lru_cache(maxsize=None)
    def observation_space(self, agent):
        return spaces.Box(low=0.0, high=np.inf, shape=(len(OBS_SCALE),), dtype=np.float32)

    @functools.lru_cache(maxsize=None)
    def action_space(self, agent):
        return spaces.Discrete(self.n_actions)

    def state(self) -> np.ndarray:
        """Global state for centralised training: all observations plus the Fog load and the epoch traffic."""
        m = self._last
        g = np.array([m.glob[1], m.glob[2] / 20.0, m.glob[3] / self.rw["bytes_scale"]], dtype=np.float32)
        return np.concatenate([(m.obs * OBS_SCALE).ravel(), g]).astype(np.float32)

    # -- API ------------------------------------------------------------------------------------------------------
    def reset(self, seed: int | None = None, options: dict | None = None):
        args = dict(self.sim_args)
        if seed is not None:
            args["seed"] = int(seed)
        args.setdefault("seed", 1)
        if options:
            args.update(options)
        self._last = self._bridge.reset(args)
        self.agents = list(self.possible_agents)
        self._totals = np.zeros(6)
        return self._obs(), {a: {} for a in self.agents}

    def step(self, actions: dict):
        act = np.array([int(actions[a]) for a in self.possible_agents], dtype=np.uint8)
        if act.max(initial=0) >= self.n_actions:
            raise ValueError("action out of range")
        m = self._bridge.step(act)
        self._last = m
        r, comp = self._reward(m)
        self._totals += comp
        done = m.done
        obs = self._obs()
        rewards = {a: r for a in self.agents}
        terms = {a: done for a in self.agents}
        truncs = {a: False for a in self.agents}
        info = {"components": comp, "time_ms": float(m.glob[0])}
        if done:
            info["episode"] = self.episode_summary()
        infos = {a: info for a in self.agents}
        if done:
            self.agents = []
        return obs, rewards, terms, truncs, infos

    def close(self):
        self._bridge.close()

    def write_csv(self, prefix: str):
        """Per-tuple CSV files of the last episode, same format as EhealthFogV2 (for the paper's analysis)."""
        self._bridge.write_csv(prefix)

    # -- helpers --------------------------------------------------------------------------------------------------
    def _obs(self):
        o = self._last.obs * OBS_SCALE
        return {a: o[i] for i, a in enumerate(self.possible_agents)}

    def _reward(self, m):
        a = m.agg
        n = a.shape[0]
        D, rw = float(self.sim_args["deadline"]), self.rw
        crit = a[:, 1].sum() / D + rw["alpha"] * a[:, 2].sum()
        norm = rw["eta"] * a[:, 4].sum() / rw["norm_deadline"]
        traffic = rw["delta"] * m.glob[3] / rw["bytes_scale"]
        r = -(crit + norm) / n - traffic
        comp = np.array([a[:, 0].sum(), a[:, 1].sum(), a[:, 2].sum(), a[:, 3].sum(), a[:, 4].sum(), m.glob[3]])
        return float(r), comp

    def episode_summary(self) -> dict:
        t = self._totals
        return {
            "critical": int(t[0]),
            "critical_mean_ms": float(t[1] / max(t[0], 1)),
            "deadline_miss_rate": float(t[2] / max(t[0], 1)),
            "normal": int(t[3]),
            "normal_mean_ms": float(t[4] / max(t[3], 1)),
            "edge_to_fog_MB": float(t[5] / 1e6),
        }
