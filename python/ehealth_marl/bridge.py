"""Starts one JVM running org.fog.test.perfeval.ehealth.RlBridge and talks to it through Py4J."""
from __future__ import annotations

import os
import struct
import subprocess
import threading
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import logging

from py4j.java_gateway import GatewayParameters, JavaGateway

logging.getLogger("py4j").setLevel(logging.WARNING)   # EPyMARL sets the root logger to DEBUG

REPO = Path(__file__).resolve().parents[2]


def default_classpath() -> str:
    """build/ (compiled by python/build_java.sh) plus the jars of the repository."""
    sep = os.pathsep
    jars = REPO / "jars"
    return sep.join([str(REPO / "build"), str(jars / "*"), str(jars / "commons-math3-3.5" / "*")])


@dataclass
class Message:
    done: bool
    obs: np.ndarray    # (n_agents, obs_dim): raw observations
    agg: np.ndarray    # (n_agents, 5): critical delivered, sum latency, misses, normal completed, sum latency
    glob: np.ndarray   # (6,): time ms, fog util, fog analysis backlog, edge->fog bytes, critical pending, normal pending

    @staticmethod
    def parse(buf: bytes) -> "Message":
        status = struct.unpack_from(">i", buf, 0)[0]
        if status < 0:
            raise RuntimeError("simulation failed:\n" + bytes(buf[4:]).decode("utf-8", "replace"))
        n, od, ad, gd = struct.unpack_from(">4i", buf, 4)
        v = np.frombuffer(buf, dtype=">f4", offset=20).astype(np.float32)
        obs = v[: n * od].reshape(n, od)
        agg = v[n * od : n * od + n * ad].reshape(n, ad)
        glob = v[n * od + n * ad : n * od + n * ad + gd]
        return Message(status == 1, obs, agg, glob)


class SimBridge:
    """One simulator (one JVM). Episodes run one after the other in the same JVM."""

    def __init__(self, classpath: str | None = None, xmx: str = "1500m", java: str = "java"):
        cmd = [java, f"-Xmx{xmx}", "-cp", classpath or default_classpath(),
               "org.fog.test.perfeval.ehealth.RlBridge", "0"]
        self._proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, text=True)   # stdin: JVM exits when we die
        port = None
        lines = []
        for line in self._proc.stdout:
            lines.append(line)
            if line.startswith("RLBRIDGE_READY"):
                port = int(line.split()[1])
                break
        if port is None:
            raise RuntimeError("could not start the JVM:\n" + "".join(lines))
        # keep reading the JVM output: iFogSim prints a lot, and a full pipe would block the simulation
        self.log = deque(lines, maxlen=200)
        threading.Thread(target=self._drain, daemon=True).start()
        self._gw = JavaGateway(gateway_parameters=GatewayParameters(port=port, auto_convert=True))
        self._java = self._gw.entry_point

    def _drain(self):
        for line in self._proc.stdout:
            self.log.append(line)

    def reset(self, args: dict) -> Message:
        line = " ".join(f"{k}={v}" for k, v in args.items())
        return Message.parse(self._java.reset(line))

    def step(self, actions: np.ndarray) -> Message:
        return Message.parse(self._java.step(bytearray(np.asarray(actions, dtype=np.uint8).tobytes())))

    def write_csv(self, prefix: str) -> None:
        self._java.writeCsv(str(prefix))

    def close(self) -> None:
        try:
            self._java.abort()
            self._gw.shutdown()
        except Exception:
            pass
        if self._proc.poll() is None:
            self._proc.kill()
            self._proc.wait()

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass
