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
 * Decision epochs of the mobile scenario (phase B). At each epoch the patients move, handovers update the
 * attachment of their devices, and one message with the (normalised) observations and the reward components of
 * the epoch is exchanged with Python. The action of agent p is one byte: target + 4 * migration + 16 * routine target, with
 * target 0 = own device, 1 = service host, 2 = Cloud, 3 = CriticalityAware rule (baselines) and
 * migration 0 = keep the host, 1 = move the service to the current Edge server, 2 = to its Fog node.
 * Message layout: as RlController.
 */
public class RlMobileController extends Controller {

    private enum Tag implements org.cloudbus.cloudsim.core.CloudSimTags { EPOCH, DRAIN_CHECK }

    public static final int OBS_DIM = 20;
    /** per agent: critical delivered, sum latency, misses, normal completed, sum latency, migrations */
    public static final int AGG_DIM = 6;
    /** time, mean Edge-server utilisation, mean Fog utilisation, backhaul bytes, migration bytes,
     *  handovers, critical pending */
    public static final int GLOB_DIM = 7;

    double epochMs = 50.0, deadlineMs = 20.0, drainCapMs = 2000.0;

    private final RlBridge bridge;
    private final RlNetwork net;
    private final RlMobileDevice[] devs;
    private int critIdx = 0, normIdx = 0;
    private long lastBackhaul = 0, lastMig = 0, lastHandovers = 0;
    private double lastMove = 0.0;
    private boolean finished = false;

    public RlMobileController(String name, List<FogDevice> all, List<Sensor> sensors, List<Actuator> acts,
                              RlBridge bridge, RlNetwork net, RlMobileDevice[] devs) {
        super(name, all, sensors, acts);
        this.bridge = bridge;
        this.net = net;
        this.devs = devs;
    }

    @Override
    public void startEntity() {
        super.startEntity();
        sendNow(getId(), Tag.EPOCH);
    }

    @Override
    public void processEvent(SimEvent ev) {
        if (finished) return;
        if (ev.getTag() == Tag.EPOCH) {
            mobility();
            byte[] actions = bridge.exchange(message(0));
            if (actions == null || actions.length == 0) { end(); return; }
            double now = CloudSim.clock();
            for (int p = 0; p < devs.length; p++) {
                int a = actions[p] & 0xFF;
                RlMobileDevice.TARGET[p] = a % 4;
                int m = (a % 16) / 4;
                if (RlMobileDevice.NTARGET.length > 0) RlMobileDevice.NTARGET[p] = a / 16;
                if (m == 1) net.migrate(p, net.attached[p], now);
                else if (m == 2) net.migrate(p, net.fogOf.get(net.attached[p]), now);
            }
            if (now + epochMs < Metrics.GEN_END_MS) send(getId(), epochMs, Tag.EPOCH);
            else send(getId(), Math.max(Metrics.GEN_END_MS - now, 0.0) + 1.0, Tag.DRAIN_CHECK);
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
        if (ev.getTag() == FogEvents.STOP_SIMULATION) {
            bridge.publish(message(1));
            end();
            return;
        }
        super.processEvent(ev);
    }

    private void mobility() {
        double now = CloudSim.clock();
        if (now > lastMove) net.move(now - lastMove);
        lastMove = now;
        for (int p = 0; p < devs.length; p++) {
            if (devs[p].getParentId() != net.attached[p]) devs[p].setParentId(net.attached[p]);   // HISTORY tuples
        }
    }

    private void end() {
        finished = true;
        CloudSim.terminateSimulation();
    }

    private static int backlog(Map<String, Integer> b, String m) {
        Integer v = b.get(m);
        return v == null ? 0 : v;
    }

    private CriticalityAwareFogDevice dev(int id) {
        return (CriticalityAwareFogDevice) CloudSim.getEntity(id);
    }

    private byte[] message(int status) {
        double now = CloudSim.clock();
        int n = devs.length;
        float[][] agg = new float[n][AGG_DIM];
        List<double[]> crit = Metrics.critical;
        for (; critIdx < crit.size(); critIdx++) {
            double[] r = crit.get(critIdx);
            float[] a = agg[(int) r[0]];
            a[0] += 1; a[1] += (float) r[2]; if (r[2] > deadlineMs) a[2] += 1;
        }
        List<double[]> norm = Metrics.normal;
        for (; normIdx < norm.size(); normIdx++) {
            double[] r = norm.get(normIdx);
            float[] a = agg[(int) r[0]];
            a[3] += 1; a[4] += (float) r[2];
        }
        for (int p = 0; p < n; p++) { agg[p][5] = net.epochMigrations[p]; net.epochMigrations[p] = 0; }

        ByteBuffer bb = ByteBuffer.allocate(20 + 4 * (n * OBS_DIM + n * AGG_DIM + GLOB_DIM));
        bb.putInt(status).putInt(n).putInt(OBS_DIM).putInt(AGG_DIM).putInt(GLOB_DIM);
        for (int p = 0; p < n; p++) {
            RlMobileDevice d = devs[p];
            Map<String, Integer> b = d.backlog();
            int h = net.host[p], e = net.attached[p], f = net.fogOf.get(e);
            CriticalityAwareFogDevice hd = dev(h);
            float[] a = agg[p];
            bb.putFloat((float) d.windowUtilization(now));                                   // 0 own utilisation
            bb.putFloat(backlog(b, CriticalityAwareFogDevice.ANALYSIS) / 5f);                // 1 own analysis queue
            bb.putFloat(backlog(b, "Routine_Module") / 20f);                                 // 2 own routine queue
            bb.putFloat(backlog(b, "Filtering_Module") / 5f);                                // 3 own filtering queue
            bb.putFloat((float) hd.windowUtilization(now));                                  // 4 host utilisation
            bb.putFloat(backlog(hd.backlog(), CriticalityAwareFogDevice.ANALYSIS) / 20f);     // 5 host queue
            bb.putFloat((float) (net.up(p, h, 20000, false) / deadlineMs));                  // 6 delay to host / D
            bb.putFloat(h == e ? 1f : 0f);                                                   // 7 host is current Edge
            bb.putFloat(net.tier.get(h) == RlNetwork.FOG ? 1f : 0f);                         // 8 host is a Fog node
            bb.putFloat((float) dev(e).windowUtilization(now));                              // 9 current Edge util
            bb.putFloat((float) dev(f).windowUtilization(now));                              // 10 current Fog util
            bb.putFloat((float) (Math.max(0.0, net.migratingUntil[p] - now) / 1000.0));      // 11 migration left (s)
            bb.putFloat(d.epochCritical / 5f);                                               // 12 critical in epoch
            bb.putFloat(a[0] > 0 ? a[1] / a[0] / (float) deadlineMs : 0f);                   // 13 mean latency / D
            bb.putFloat(net.epochHandovers[p] > 0 ? 1f : 0f);                                // 14 handover in epoch
            bb.putFloat((float) (now / Metrics.GEN_END_MS));                                 // 15 time
            // probes of the current one-way delay of a window (queues included, nothing reserved)
            bb.putFloat((float) (net.up(p, net.cloudId, 20000, false) / (10 * deadlineMs))); // 16 delay to Cloud / 10D
            bb.putFloat((float) (net.up(p, e, 20000, false) / deadlineMs));                  // 17 delay to current Edge / D
            bb.putFloat((float) (net.up(p, f, 20000, false) / deadlineMs));                  // 18 delay to its Fog / D
            bb.putFloat(backlog(dev(e).backlog(), CriticalityAwareFogDevice.ANALYSIS) / 20f); // 19 current Edge queue
            d.epochCritical = 0; d.epochOffloaded = 0; net.epochHandovers[p] = 0;
        }
        for (int p = 0; p < n; p++) for (int k = 0; k < AGG_DIM; k++) bb.putFloat(agg[p][k]);
        double ue = 0, uf = 0;
        for (int id : net.edgeIds) ue += dev(id).windowUtilization(now);
        for (int id : net.fogIds) uf += dev(id).windowUtilization(now);
        bb.putFloat((float) now).putFloat((float) (ue / net.edgeIds.size())).putFloat((float) (uf / net.fogIds.size()))
          .putFloat(net.backhaulBytes - lastBackhaul).putFloat(net.migrationBytes - lastMig)
          .putFloat(net.handovers - lastHandovers)
          .putFloat(Metrics.criticalLabeledCount - Metrics.criticalDoneCount);
        lastBackhaul = net.backhaulBytes; lastMig = net.migrationBytes; lastHandovers = net.handovers;
        return bb.array();
    }
}
