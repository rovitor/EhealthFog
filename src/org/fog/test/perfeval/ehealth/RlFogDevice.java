package org.fog.test.perfeval.ehealth;

import java.util.List;

import org.cloudbus.cloudsim.Storage;
import org.cloudbus.cloudsim.VmAllocationPolicy;
import org.cloudbus.cloudsim.core.CloudSim;
import org.cloudbus.cloudsim.core.SimEvent;
import org.fog.entities.FogDeviceCharacteristics;
import org.fog.entities.Tuple;

/**
 * Gateway whose forwarding decision for critical tuples is set from outside (multi-agent RL), one action per
 * patient, refreshed at every decision epoch by {@link RlController}. Everything else (processor sharing, exact
 * completion times, unicast results, utilisation and energy accounting) is inherited unchanged from
 * {@link CriticalityAwareFogDevice}, which must run with {@code POLICY = LOCAL} so that its own rule never fires.
 *
 * Actions: {@link #LOCAL} process at the gateway, {@link #FOG} forward to the parent Fog node,
 * {@link #RULE} apply the CriticalityAware rule of the Sensors paper (used for baselines inside the same env).
 */
public class RlFogDevice extends CriticalityAwareFogDevice {

    public static final int LOCAL = 0, FOG = 1, RULE = 2;

    /** Current action of every patient (index = patient). Written by RlController between epochs. */
    public static int[] ACTIONS = new int[0];

    // per-epoch counters, reset by the controller after each observation
    int epochCritical = 0, epochOffloaded = 0;

    public RlFogDevice(String name, FogDeviceCharacteristics characteristics, VmAllocationPolicy vmAllocationPolicy,
            List<Storage> storageList, double schedulingInterval, double uplinkBandwidth, double downlinkBandwidth,
            double uplinkLatency, double ratePerMips, Role role, int patientIndex) throws Exception {
        super(name, characteristics, vmAllocationPolicy, storageList, schedulingInterval, uplinkBandwidth,
                downlinkBandwidth, uplinkLatency, ratePerMips, role, patientIndex);
    }

    @Override
    protected void processTupleArrival(SimEvent ev) {
        Tuple tuple = (Tuple) ev.getData();
        if (getRole() == Role.EDGE && tuple.getDirection() == Tuple.UP
                && CRITICAL.equals(tuple.getTupleType()) && ANALYSIS.equals(tuple.getDestModuleName())) {
            double now = CloudSim.clock();
            int a = ACTIONS[getPatientIndex()];
            boolean offload;
            if (a == FOG) {
                offload = true;
            } else if (a == RULE) {
                double u = windowUtilization(now);
                double uf = ((CriticalityAwareFogDevice) CloudSim.getEntity(getParentId())).windowUtilization(now);
                offload = u >= THRESHOLD && uf < FOG_THRESHOLD;
            } else {
                offload = false;
            }
            epochCritical++;
            if (offload) {
                // same path as ALWAYS_FOG in CriticalityAwareFogDevice
                epochOffloaded++;
                Metrics.decision(tuple.getActualTupleId(), getPatientIndex(), now, windowUtilization(now), true);
                sendUp(tuple);
                return;
            }
            // local: the parent class (POLICY = LOCAL) records the decision and queues the tuple
        }
        super.processTupleArrival(ev);
    }
}
