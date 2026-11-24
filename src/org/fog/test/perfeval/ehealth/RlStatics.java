package org.fog.test.perfeval.ehealth;

import java.lang.reflect.Field;
import java.util.Collection;
import java.util.Map;

import org.fog.utils.FogUtils;

/**
 * Clears the static state that iFogSim, CloudSim and the e-health metrics keep between runs, so that several
 * episodes can run in one JVM. CloudSim's own state is reset by CloudSim.init. Private fields are reset by
 * reflection so that the Sensors code (v1.2.0) stays unchanged; the episode-reproducibility test checks that a
 * second episode in the same JVM gives exactly the same result as the first.
 */
final class RlStatics {

    private RlStatics() {}

    static void reset() throws Exception {
        Metrics.critical.clear();
        Metrics.normal.clear();
        Metrics.decisions.clear();
        Metrics.labels.clear();
        Metrics.emittedCount = 0; Metrics.normalDoneCount = 0;
        Metrics.criticalLabeledCount = 0; Metrics.criticalDoneCount = 0;
        Metrics.currentSample = -1;
        clear(Metrics.class, "emitted");
        clear(Metrics.class, "offloadedById");
        clear(Metrics.class, "utilById");
        set(Metrics.class, "nextId", 1);
        NetworkBytes.total = 0;
        NetworkBytes.edgeToFog = 0;
        set(org.fog.utils.TimeKeeper.class, "instance", null);
        set(org.fog.utils.NetworkUsageMonitor.class, "networkUsage", 0.0);
        set(org.fog.utils.MigrationDelayMonitor.class, "migrationDelay", 0.0);
        set(FogUtils.class, "TUPLE_ID", 1);
        set(FogUtils.class, "ENTITY_ID", 1);
        set(FogUtils.class, "ACTUAL_TUPLE_ID", 1);
        FogUtils.appIdToGeoCoverageMap.clear();
        RlNetwork.CURRENT = null;
    }

    private static Field field(Class<?> c, String name) throws Exception {
        Field f = c.getDeclaredField(name);
        f.setAccessible(true);
        return f;
    }

    private static void set(Class<?> c, String name, Object v) throws Exception {
        field(c, name).set(null, v);
    }

    private static void clear(Class<?> c, String name) throws Exception {
        Object o = field(c, name).get(null);
        if (o instanceof Map) ((Map<?, ?>) o).clear();
        else if (o instanceof Collection) ((Collection<?>) o).clear();
    }
}
