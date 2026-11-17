package org.fog.test.perfeval.ehealth;

import java.nio.ByteBuffer;
import java.util.List;
import java.util.Map;

import org.cloudbus.cloudsim.core.CloudSim;
import org.cloudbus.cloudsim.core.SimEvent;
import org.fog.entities.Actuator;
import org.fog.entities.FogDevice;
import org.fog.entities.Sensor;
import org.fog.placement.Controller;
import org.fog.utils.FogEvents;

/**
 * Controller that turns the simulation into a multi-agent environment with synchronous decision epochs.
 *
 * Every EPOCH_MS it builds one message (observations of all agents plus the reward components of the epoch that
 * just ended), hands it to Python through {@link RlBridge#exchange(byte[])}, waits for the joint action and
 * applies it to {@link RlFogDevice#ACTIONS}. After the end of sample generation the run drains (no decisions)
 * until every sample has been processed or the drain cap is reached; the last message has status DONE.
 *
 * Message layout (big-endian): int32 status (0 running, 1 done), int32 nAgents, int32 obsDim, int32 aggDim,
 * int32 globDim, then float32 obs[nAgents][obsDim], float32 agg[nAgents][aggDim], float32 glob[globDim].
 * The reward is computed in Python from agg/glob, so its weights can change without recompiling.
 */
public class RlController extends Controller {

    private enum Tag implements org.cloudbus.cloudsim.core.CloudSimTags { EPOCH, DRAIN_CHECK }

    public static final int OBS_DIM = 10;
    /** per agent: critical delivered, sum of their latency (ms), deadline misses, normal completed, sum latency */
    public static final int AGG_DIM = 5;
    /** global: time (ms), fog util, fog analysis backlog, edge->fog bytes, critical pending, normal pending */
    public static final int GLOB_DIM = 6;

    double epochMs = 50.0, deadlineMs = 20.0, drainCapMs = 2000.0;

    private final RlBridge bridge;
    private final RlFogDevice[] edges;
    private final RlFogDevice fog;
    private int critIdx = 0, normIdx = 0;
    private long lastBytes = 0;
    private boolean finished = false;

    public RlController(String name, List<FogDevice> devs, List<Sensor> sensors, List<Actuator> acts,
                        RlBridge bridge, RlFogDevice[] edges, RlFogDevice fog) {
        super(name, devs, sensors, acts);
        this.bridge = bridge;
        this.edges = edges;
        this.fog = fog;
    }

    @Override
    public void startEntity() {
        super.startEntity();
        // first decision at t = 0: the agents choose before any sample arrives
        sendNow(getId(), Tag.EPOCH);
    }

    @Override
    public void processEvent(SimEvent ev) {
        if (finished) return;
        if (ev.getTag() == Tag.EPOCH) {
            byte[] actions = bridge.exchange(message(0));
            if (actions == null || actions.length == 0) { end(); return; }          // aborted by Python
            for (int i = 0; i < edges.length; i++) RlFogDevice.ACTIONS[i] = actions[i];
            double next = CloudSim.clock() + epochMs;
            if (next < Metrics.GEN_END_MS) send(getId(), epochMs, Tag.EPOCH);
            else send(getId(), Math.max(Metrics.GEN_END_MS - CloudSim.clock(), 0.0) + 1.0, Tag.DRAIN_CHECK);
            return;
        }
        if (ev.getTag() == Tag.DRAIN_CHECK) {
            if (Metrics.drained() || CloudSim.clock() >= Metrics.GEN_END_MS + drainCapMs) {
                bridge.publish(message(1));
                end();
            } else {
                send(getId(), 1.0, Tag.DRAIN_CHECK);
            }
            return;
        }
        if (ev.getTag() == FogEvents.STOP_SIMULATION) {      // safety cap of iFogSim
            bridge.publish(message(1));
            end();
            return;
        }
        super.processEvent(ev);
    }

    private void end() {
        finished = true;
        CloudSim.terminateSimulation();
    }

    private static int analysisBacklog(Map<String, Integer> b, String m) {
        Integer v = b.get(m);
        return v == null ? 0 : v;
    }

    private byte[] message(int status) {
        double now = CloudSim.clock();
        int n = edges.length;
        float[][] agg = new float[n][AGG_DIM];
        // reward components since the previous message
        List<double[]> crit = Metrics.critical;
        for (; critIdx < crit.size(); critIdx++) {
            double[] r = crit.get(critIdx);       // {patient, emit, latency, offloaded, util}
            float[] a = agg[(int) r[0]];
            a[0] += 1; a[1] += (float) r[2]; if (r[2] > deadlineMs) a[2] += 1;
        }
        List<double[]> norm = Metrics.normal;
        for (; normIdx < norm.size(); normIdx++) {
            double[] r = norm.get(normIdx);       // {patient, emit, latency}
            float[] a = agg[(int) r[0]];
            a[3] += 1; a[4] += (float) r[2];
        }
        double uf = fog.windowUtilization(now);
        int fogQ = analysisBacklog(fog.backlog(), CriticalityAwareFogDevice.ANALYSIS);

        ByteBuffer bb = ByteBuffer.allocate(20 + 4 * (n * OBS_DIM + n * AGG_DIM + GLOB_DIM));
        bb.putInt(status).putInt(n).putInt(OBS_DIM).putInt(AGG_DIM).putInt(GLOB_DIM);
        for (int i = 0; i < n; i++) {
            RlFogDevice e = edges[i];
            Map<String, Integer> b = e.backlog();
            float[] a = agg[i];
            bb.putFloat((float) e.windowUtilization(now));
            bb.putFloat(analysisBacklog(b, CriticalityAwareFogDevice.ANALYSIS));
            bb.putFloat(analysisBacklog(b, "Routine_Module"));
            bb.putFloat(analysisBacklog(b, "Filtering_Module"));
            bb.putFloat((float) uf);
            bb.putFloat(fogQ);
            bb.putFloat(e.epochCritical);
            bb.putFloat(a[0] > 0 ? a[1] / a[0] : 0f);
            bb.putFloat(e.epochCritical > 0 ? (float) e.epochOffloaded / e.epochCritical : 0f);
            bb.putFloat((float) (now / Metrics.GEN_END_MS));
            e.epochCritical = 0; e.epochOffloaded = 0;
        }
        for (int i = 0; i < n; i++) for (int k = 0; k < AGG_DIM; k++) bb.putFloat(agg[i][k]);
        long bytes = NetworkBytes.edgeToFog;
        bb.putFloat((float) now).putFloat((float) uf).putFloat(fogQ).putFloat(bytes - lastBytes)
          .putFloat(Metrics.criticalLabeledCount - Metrics.criticalDoneCount)
          .putFloat(Metrics.emittedCount - Metrics.normalDoneCount);
        lastBytes = bytes;
        return bb.array();
    }
}
