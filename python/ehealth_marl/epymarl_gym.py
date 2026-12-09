"""Gymnasium adapter for EPyMARL (`env=gymma`): Tuple action/observation spaces, one entry per agent.

EPyMARL key:  ehealth_marl.epymarl_gym:ehealth-mobile-v0   (or ehealth-ward-v0); PYTHONPATH must contain python/.
Keyword arguments from `env_args` (other than EPyMARL's own) go to the simulator, except those that start
with `rw_`, which set the reward weights (e.g. env_args.rw_beta=0.5), and `n_targets` / `n_actions`.
Every reset without an explicit seed uses the next seed, so that consecutive training episodes differ; the
first seed is `seed0` (default 1000; evaluation runs use other seeds).

The final step of an episode returns the reward of the drain phase (the PettingZoo wrapper of EPyMARL drops it)
and, in `info`, the episode summary (mean latency of critical tuples, deadline misses, migrations, ...), which
EPyMARL logs.
"""
from __future__ import annotations

import gymnasium as gym
import numpy as np
from gymnasium.spaces import Tuple

from .env import EhealthWardEnv
from .mobile_env import EhealthMobileEnv


class EhealthGym(gym.Env):
    metadata = {"render_modes": []}

    def __init__(self, scenario: str = "mobile", seed0: int = 1000, **kw):
        reward = {k[3:]: v for k, v in kw.items() if k.startswith("rw_")}
        sim = {k: v for k, v in kw.items() if not k.startswith("rw_") and k not in ("n_targets", "n_actions", "n_normal")}
        if scenario == "mobile":
            self._env = EhealthMobileEnv(sim=sim, reward=reward, n_targets=int(kw.get("n_targets", 3)),
                                         n_normal=int(kw.get("n_normal", 1)))
        else:
            self._env = EhealthWardEnv(sim=sim, reward=reward, n_actions=int(kw.get("n_actions", 2)))
        self.agents = list(self._env.possible_agents)
        self.n_agents = len(self.agents)
        self.action_space = Tuple(tuple(self._env.action_space(a) for a in self.agents))
        self.observation_space = Tuple(tuple(self._env.observation_space(a) for a in self.agents))
        self._next_seed = int(seed0)

    def seed(self, seed=None):
        """Called once by EPyMARL's GymmaWrapper: the first episode then uses this seed, the next ones seed+1, ..."""
        if seed is not None:
            self._next_seed = int(seed)

    def reset(self, seed=None, options=None):
        if seed is not None:
            self._next_seed = int(seed)
        s = self._next_seed
        self._next_seed += 1
        obs, _ = self._env.reset(seed=s, options=options)
        return tuple(obs[a] for a in self.agents), {}

    def step(self, actions):
        obs, rew, term, trunc, info = self._env.step({a: int(x) for a, x in zip(self.agents, actions)})
        done = all(term.values())
        out = info[self.agents[0]].get("episode", {}) if done else {}
        return (tuple(obs[a] for a in self.agents), [rew[a] for a in self.agents], done,
                all(trunc.values()), dict(out))

    def close(self):
        self._env.close()


gym.register("ehealth-mobile-v0", entry_point="ehealth_marl.epymarl_gym:EhealthGym", kwargs={"scenario": "mobile"})
gym.register("ehealth-ward-v0", entry_point="ehealth_marl.epymarl_gym:EhealthGym", kwargs={"scenario": "ward"})
