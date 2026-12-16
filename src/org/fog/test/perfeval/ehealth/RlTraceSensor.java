package org.fog.test.perfeval.ehealth;

import java.io.BufferedReader;
import java.io.FileReader;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

import org.cloudbus.cloudsim.UtilizationModelFull;
import org.cloudbus.cloudsim.core.CloudSim;
import org.cloudbus.cloudsim.core.SimEvent;
import org.fog.application.AppEdge;
import org.fog.entities.Sensor;
import org.fog.entities.Tuple;
import org.fog.utils.FogEvents;
import org.fog.utils.FogUtils;
import org.fog.utils.distribution.Distribution;

/**
 * Sensor like TrackedSensor, but the criticality label of each sample is read from a recorded sequence of beat
 * annotations instead of an independent draw with probability p. Each patient is assigned one record and each of
 * its sensors reads the record beat by beat from a seeded random offset (wrapping around), so the labels keep the
 * bursts and the per-patient heterogeneity of real arrhythmias. Same label sequence for every policy (same seed).
 * Metrics is not modified: the label is forced through Metrics.ANOMALY (1 = critical, 0 = not) for that call only.
 */
public class RlTraceSensor extends Sensor {

    private static List<String> records;      // one string of '0'/'1' per record

    /** Loads the trace file once (lines "record,0101..."; '#' starts a comment). */
    public static synchronized void load(String path) {
        if (records != null) return;
        List<String> r = new ArrayList<>();
        try (BufferedReader in = new BufferedReader(new FileReader(path))) {
            String line;
            while ((line = in.readLine()) != null) {
                if (line.isEmpty() || line.startsWith("#")) continue;
                r.add(line.substring(line.indexOf(',') + 1));
            }
        } catch (IOException ex) { throw new RuntimeException("cannot read anomaly trace " + path, ex); }
        if (r.isEmpty()) throw new IllegalStateException("empty anomaly trace " + path);
        records = r;
    }

    public static int recordCount() { return records.size(); }

    private static double keepProb = 1.0;     // probability of keeping each run of abnormal beats

    /**
     * Rescales the labels to a target mean abnormal rate (anomalyTraceRate) by keeping each whole run of abnormal
     * beats with probability target / (mean abnormal fraction over records). Runs are kept or dropped as a whole,
     * so bursts and the ranking of patients are preserved. A target of 0 or below leaves the trace unchanged.
     */
    public static synchronized void setTargetRate(double target) {
        if (target <= 0) { keepProb = 1.0; return; }
        double m = 0;
        for (String r : records) { int c = 0; for (int i = 0; i < r.length(); i++) if (r.charAt(i) == '1') c++; m += (double) c / r.length(); }
        m /= records.size();
        keepProb = Math.min(1.0, target / m);
    }

    private static String thin(String s, Random rnd) {
        if (keepProb >= 1.0) return s;
        StringBuilder b = new StringBuilder(s);
        int i = 0;
        while (i < b.length()) {
            if (b.charAt(i) != '1') { i++; continue; }
            int j = i; while (j < b.length() && b.charAt(j) == '1') j++;
            if (rnd.nextDouble() >= keepProb) for (int k = i; k < j; k++) b.setCharAt(k, '0');
            i = j;
        }
        return b.toString();
    }

    private final int patient;
    private final long sensorKey;
    private long index = 0;
    private final String seq;
    private int pos;

    public RlTraceSensor(String name, String tupleType, int userId, String appId, Distribution dist,
                         int patient, int sensorSlot, long seed) {
        super(name, tupleType, userId, appId, dist);
        this.patient = patient;
        this.sensorKey = 2L * patient + sensorSlot;
        Random rnd = new Random(seed * 7919L + patient);           // same record for both sensors of a patient
        this.seq = thin(records.get(rnd.nextInt(records.size())), new Random(seed * 15485863L + patient));
        Random off = new Random(seed * 104729L + sensorKey);
        this.pos = off.nextInt(seq.length());
    }

    @Override
    public void processEvent(SimEvent ev) {
        if (ev.getTag() == FogEvents.EMIT_TUPLE && CloudSim.clock() >= Metrics.GEN_END_MS) return;
        super.processEvent(ev);
    }

    @Override
    public void transmit() {
        AppEdge e = null;
        for (AppEdge edge : getApp().getEdges())
            if (edge.getSource().equals(getTupleType())) e = edge;
        Tuple t = new Tuple(getAppId(), FogUtils.generateTupleId(), Tuple.UP,
                (long) e.getTupleCpuLength(), 1, (long) e.getTupleNwLength(), getOutputSize(),
                new UtilizationModelFull(), new UtilizationModelFull(), new UtilizationModelFull());
        t.setUserId(getUserId());
        t.setTupleType(getTupleType());
        t.setDestModuleName(e.getDestination());
        t.setSrcModuleName(getSensorName());
        t.setDestinationDeviceId(getGatewayDeviceId());
        boolean crit = seq.charAt(pos) == '1';
        pos = (pos + 1) % seq.length();
        double saved = Metrics.ANOMALY;
        Metrics.ANOMALY = crit ? 1.0 : 0.0;   // uniform() is in [0,1): 1.0 forces critical, 0.0 forces normal
        try {
            t.setActualTupleId(Metrics.newSample(patient, sensorKey, index++, CloudSim.clock()));
        } finally {
            Metrics.ANOMALY = saved;
        }
        send(getGatewayDeviceId(), getLatency(), FogEvents.TUPLE_ARRIVAL, t);
    }
}
