package org.fog.test.perfeval.ehealth;

import java.util.List;

import org.cloudbus.cloudsim.Storage;
import org.cloudbus.cloudsim.VmAllocationPolicy;
import org.cloudbus.cloudsim.core.CloudSim;
import org.cloudbus.cloudsim.core.SimEvent;
import org.fog.entities.FogDeviceCharacteristics;
import org.fog.entities.Tuple;
import org.fog.utils.FogEvents;

/**
 * Device of the mobile scenario (phase B). A patient device (role EDGE, as the gateway of the Sensors paper) sends
 * each critical window where the current action of its agent says: its own processor, the server that hosts its
 * analysis service ({@link RlNetwork#host}), or the Cloud. Servers (Edge servers and Fog nodes, role FOG; the
 * Cloud) execute the window with the inherited processor-sharing model and return the result directly to the
 * patient's current position. Delays come from {@link RlNetwork}. With normalOffload=1 the agent also chooses where the
 * routine (NORMAL) windows run: its own device or the service host ({@link #NTARGET}); the routine result (HISTORY)
 * then goes up to the Cloud storage from that server.
 */
public class RlMobileDevice extends CriticalityAwareFogDevice {

    public static final int LOCAL = 0, HOST = 1, CLOUD_T = 2, RULE = 3;

    /** Current target of every patient (index = patient), set by RlMobileController. */
    public static int[] TARGET = new int[0];

    /** Where each patient's routine (NORMAL) windows go: 0 own device, 1 service host (needs normalOffload=1). */
    public static int[] NTARGET = new int[0];

    /** Admission control for routine windows on the servers: a server that already holds this many routine windows
     *  (queued or running) refuses new ones, which then run on the patient's device. 0 = no limit. */
    public static int ROUTINE_CAP = 0;

    /** If > 0, the admission limit of each server scales with its capacity: max(1, floor(k * MIPS / 1000)),
     *  replacing {@link #ROUTINE_CAP}. */
    public static double ROUTINE_CAP_PER_KMIPS = 0;

    static int routineCap(CriticalityAwareFogDevice d) {
        if (ROUTINE_CAP_PER_KMIPS > 0)
            return Math.max(1, (int) Math.floor(ROUTINE_CAP_PER_KMIPS * d.getHost().getTotalMips() / 1000.0));
        return ROUTINE_CAP;
    }

    /** 1: a refused routine window first travels to the server and back (it learns of the refusal there), so it
     *  reaches the device's own queue one round trip later; 0: the device knows the server state for free. */
    public static int REJECT_RTT = 0;

    /** Routine windows that came back refused and must now run locally. */
    static final java.util.Set<Integer> REFUSED = new java.util.HashSet<>();

    int epochCritical = 0, epochOffloaded = 0;

    public RlMobileDevice(String name, FogDeviceCharacteristics characteristics, VmAllocationPolicy vmAllocationPolicy,
            List<Storage> storageList, double schedulingInterval, double uplinkBandwidth, double downlinkBandwidth,
            double uplinkLatency, double ratePerMips, Role role, int patientIndex) throws Exception {
        super(name, characteristics, vmAllocationPolicy, storageList, schedulingInterval, uplinkBandwidth,
                downlinkBandwidth, uplinkLatency, ratePerMips, role, patientIndex);
    }

    @Override
    protected void processTupleArrival(SimEvent ev) {
        Tuple tuple = (Tuple) ev.getData();
        RlNetwork net = RlNetwork.CURRENT;
        if (getRole() == Role.EDGE && tuple.getDirection() == Tuple.UP
                && CRITICAL.equals(tuple.getTupleType()) && ANALYSIS.equals(tuple.getDestModuleName())) {
            int p = getPatientIndex();
            double now = CloudSim.clock();
            double u = windowUtilization(now);
            int t = TARGET[p];
            if (t == RULE) {
                // CriticalityAware rule of the Sensors paper, with the service host in the role of the Fog node
                double uh = ((CriticalityAwareFogDevice) CloudSim.getEntity(net.serviceHost(p, now))).windowUtilization(now);
                t = (u >= THRESHOLD && uh < FOG_THRESHOLD) ? HOST : LOCAL;
            }
            epochCritical++;
            if (t == HOST || t == CLOUD_T) {
                int dest = t == HOST ? net.serviceHost(p, now) : net.cloudId;
                double size = tuple.getCloudletFileSize();
                double delay = net.up(p, dest, size, true);
                if (t == HOST && dest == net.host[p]) delay = Math.max(now + delay, net.migratingUntil[p]) - now;   // wait for a migration
                NetworkBytes.total += (long) size;
                NetworkBytes.edgeToFog += (long) size;
                epochOffloaded++;
                Metrics.decision(tuple.getActualTupleId(), p, now, u, true);
                net.remote.put(tuple.getActualTupleId(), p);
                send(dest, delay, FogEvents.TUPLE_ARRIVAL, tuple);
                return;
            }
            // LOCAL: the parent class (POLICY = LOCAL) records the decision and queues the window
        }
        if (getRole() == Role.EDGE && tuple.getDirection() == Tuple.UP && NORMAL.equals(tuple.getTupleType())
                && "Routine_Module".equals(tuple.getDestModuleName()) && NTARGET.length > 0) {
            int p = getPatientIndex();
            if (REFUSED.remove(tuple.getActualTupleId())) { super.processTupleArrival(ev); return; }
            double now0 = CloudSim.clock();
            int dest0 = net.serviceHost(p, now0);
            CriticalityAwareFogDevice server = (CriticalityAwareFogDevice) CloudSim.getEntity(dest0);
            int cap = routineCap(server);
            boolean admitted = cap <= 0 || server.backlog().getOrDefault("Routine_Module", 0) < cap;
            if (NTARGET[p] == 1 && admitted) {
                double now = now0;
                int dest = dest0;
                double size = tuple.getCloudletFileSize();
                double delay = net.up(p, dest, size, true);
                if (dest == net.host[p]) delay = Math.max(now + delay, net.migratingUntil[p]) - now;   // wait for a migration
                NetworkBytes.total += (long) size;
                NetworkBytes.edgeToFog += (long) size;
                send(dest, delay, FogEvents.TUPLE_ARRIVAL, tuple);
                return;
            }
            if (NTARGET[p] == 1 && REJECT_RTT == 1) {
                double size = tuple.getCloudletFileSize();
                double rtt = net.up(p, dest0, size, true) + net.path(dest0, net.attached[p], 100, true) + net.wireless(100);
                NetworkBytes.total += (long) size;
                NetworkBytes.edgeToFog += (long) size;
                REFUSED.add(tuple.getActualTupleId());
                send(getId(), rtt, FogEvents.TUPLE_ARRIVAL, tuple);
                return;
            }
        }
        if (getRole() != Role.EDGE && tuple.getDirection() == Tuple.DOWN && RESPONSE.equals(tuple.getTupleType())) {
            Integer p = net.remote.remove(tuple.getActualTupleId());
            if (p != null) {
                double size = tuple.getCloudletFileSize();
                double delay = net.path(getId(), net.attached[p], size, true) + net.wireless(size);
                NetworkBytes.total += (long) size;
                send(net.device[p], delay, FogEvents.TUPLE_ARRIVAL, tuple);
                return;
            }
        }
        super.processTupleArrival(ev);
    }
}
