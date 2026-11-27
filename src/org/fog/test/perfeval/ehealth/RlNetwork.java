package org.fog.test.perfeval.ehealth;

import java.io.BufferedReader;
import java.io.FileReader;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

import org.cloudbus.cloudsim.core.CloudSim;

/**
 * Network, mobility and service-host model of the mobile scenario (phase B).
 *
 * Topology: EUA Melbourne CBD (dataset/edgeResources-melbCBD.csv): the data centre is the Cloud, the 12 proxies
 * are Fog nodes and the 118 gateways are Edge servers, with the parent links of the file. Patients move by random
 * waypoint inside the bounding box of the selected Edge servers and attach to the nearest one (with hysteresis).
 *
 * Service and migration (logical): every server hosts the analysis module, but the state of the analysis service
 * of patient p lives on one server, host[p] (an Edge server or a Fog node; the Cloud keeps a replica). Offloading
 * a critical window to the service means sending it to host[p]. Migrating moves the state to another server:
 * it costs stateBytes over the path and, until it completes, windows sent to the service wait for it.
 *
 * Delays are computed hop by hop along patient -wireless- Edge -backhaul- Fog -metro- Fog -backhaul- Edge, and
 * Fog -WAN- Cloud. Without contention (contention = false) each hop costs latency + bytes / bandwidth. With
 * contention, every directed wired link (Edge-Fog, Fog-Fog, Fog-Cloud) is a FIFO store-and-forward queue: a message
 * starts its transmission on a link when the link is free (busyUntil), occupies it for bytes / bandwidth and then
 * propagates for the link latency. Offloaded windows, results and service migrations share these queues, so a
 * 2 MB migration or many windows sent to the Cloud delay the traffic behind them. The wireless hop stays private
 * to each patient (as the patient uplink of iFogSim).
 *
 * Background traffic (bgUtil > 0, only with contention): every wired link also carries other traffic of the city,
 * Poisson bursts of bgBurst bytes that occupy a fraction bgUtil of its capacity. Bursts are generated lazily,
 * up to the current simulation time when a message is sent (bursts that would arrive while it travels the earlier
 * hops of its route are added later), with one random stream per link (so they do not depend on the
 * order in which the links are used or probed, nor change the mobility).
 *
 * Migration priority (migPriority, with contention): critical traffic has strict priority over service migration
 * (as with DiffServ classes). Migrations then use a separate low-priority FIFO queue on each link, served at the
 * capacity left by the background traffic, bw * (1 - bgUtil); they still queue behind each other, but no longer
 * delay offloaded windows and results.
 *
 * Live migration (liveMigration): pre-copy migration as in live VM/container migration. The state is copied while
 * the service keeps running on the old host (windows sent to the service go there), then a stop-and-copy of a
 * fraction stopCopyFrac of the state (dirty pages) is sent with critical priority; only during that downtime do
 * windows sent to the service wait. Without it, the whole transfer is downtime (phase B model).
 */
final class RlNetwork {

    static RlNetwork CURRENT;

    static final int CLOUD = 0, FOG = 1, EDGE = 2;

    // link parameters (ms, bytes per ms)
    double wLat = 1.0, wBw = 12500;         // wireless patient <-> Edge (100 Mbit/s)
    double efLat = 2.0, efBw = 10000;       // Edge <-> Fog (as Edge <-> Fog in the Sensors paper)
    double ffLat = 3.0, ffBw = 10000;       // Fog <-> Fog (metro)
    double fcLat = 100.0, fcBw = 10000;     // Fog <-> Cloud (as in the Sensors paper)
    double stateBytes = 2e6;                // state of one analysis service instance
    double hysteresis = 10.0;               // m
    boolean contention = false;             // FIFO queues on the wired links
    /** directed wired link (from << 32 | to) -> time (ms) at which it finishes its last transmission */
    final Map<Long, Double> busyUntil = new HashMap<>();
    boolean liveMigration = false;
    double stopCopyFrac = 0.05;
    boolean migPriority = false;            // windows before migrations (separate low-priority queues)
    final Map<Long, Double> busyMig = new HashMap<>();
    double bgUtil = 0.0, bgBurst = 15000;   // background utilisation of the wired links, burst size (bytes)
    private final long seed;
    /** directed wired link -> time (ms) of its next background burst, and its random stream */
    private final Map<Long, Double> nextBg = new HashMap<>();
    private final Map<Long, Random> bgRng = new HashMap<>();
    /** total time (ms) messages waited in link queues, for reporting */
    double queueWaitMs = 0.0;

    // servers: entity id -> tier, fog parent (for an Edge) or itself (for a Fog), position
    final Map<Integer, Integer> tier = new HashMap<>();
    final Map<Integer, Integer> fogOf = new HashMap<>();
    final Map<Integer, double[]> pos = new HashMap<>();
    int cloudId = -1;
    final List<Integer> edgeIds = new ArrayList<>();
    final List<Integer> fogIds = new ArrayList<>();

    // patients
    final int n;
    final double[] px, py, wx, wy, speed;
    final int[] attached, host, device;
    final double[] migratingUntil, precopyEnd;
    final int[] prevHost;
    final int[] epochMigrations, epochHandovers;
    double minX, maxX, minY, maxY, mobScale = 1.0;
    private final Random rng;

    // accounting
    long backhaulBytes = 0, migrationBytes = 0, migrations = 0, handovers = 0;
    /** sample id of a critical window sent to a server -> patient (to route the result back) */
    final Map<Integer, Integer> remote = new HashMap<>();

    RlNetwork(int patients, long seed) {
        n = patients;
        px = new double[n]; py = new double[n]; wx = new double[n]; wy = new double[n]; speed = new double[n];
        attached = new int[n]; host = new int[n]; device = new int[n]; migratingUntil = new double[n];
        precopyEnd = new double[n]; prevHost = new int[n];
        epochMigrations = new int[n]; epochHandovers = new int[n];
        rng = new Random(seed * 7919L + 17L);
        this.seed = seed;
    }

    /** Adds the background bursts that reach link key before time t to its queue. */
    private void background(long key, double bw, double t) {
        if (bgUtil <= 0) return;
        double rate = bgUtil * bw / bgBurst;   // bursts per ms
        Random r = bgRng.computeIfAbsent(key, k -> new Random(seed * 1000003L ^ k * 0x9E3779B97F4A7C15L));
        double next = nextBg.computeIfAbsent(key, k -> -Math.log(1 - r.nextDouble()) / rate);
        double busy = busyUntil.getOrDefault(key, 0.0);
        while (next <= t) {
            busy = Math.max(busy, next) + bgBurst / bw;
            next += -Math.log(1 - r.nextDouble()) / rate;
        }
        busyUntil.put(key, busy);
        nextBg.put(key, next);
    }

    /** EUA rows: {id, x (m), y (m), level, parent} in a local metric frame centred on the data centre. */
    static List<double[]> readEua(String file) throws Exception {
        List<double[]> rows = new ArrayList<>();
        double lat0 = Double.NaN, lon0 = Double.NaN;
        try (BufferedReader r = new BufferedReader(new FileReader(file))) {
            String line = r.readLine();   // header
            while ((line = r.readLine()) != null) {
                String[] f = line.split(",");
                if (f.length < 6) continue;
                double lat = Double.parseDouble(f[1].trim()), lon = Double.parseDouble(f[2].trim());
                if (Double.isNaN(lat0)) { lat0 = lat; lon0 = lon; }
                double x = (lon - lon0) * Math.cos(Math.toRadians(lat0)) * 111320.0;
                double y = (lat - lat0) * 110540.0;
                rows.add(new double[]{Integer.parseInt(f[0].trim()), x, y, Integer.parseInt(f[4].trim()),
                        Integer.parseInt(f[5].trim())});
            }
        }
        return rows;
    }

    void addServer(int id, int t, int fog, double x, double y) {
        tier.put(id, t);
        fogOf.put(id, fog);
        pos.put(id, new double[]{x, y});
        if (t == EDGE) edgeIds.add(id);
        else if (t == FOG) fogIds.add(id);
        else cloudId = id;
    }

    /** Initial positions, speeds (fraction vehFrac in vehicles at 8-14 m/s, others walking at 1-2 m/s). */
    void initPatients(double vehFrac) {
        minX = minY = Double.MAX_VALUE; maxX = maxY = -Double.MAX_VALUE;
        for (int e : edgeIds) {
            double[] q = pos.get(e);
            minX = Math.min(minX, q[0]); maxX = Math.max(maxX, q[0]);
            minY = Math.min(minY, q[1]); maxY = Math.max(maxY, q[1]);
        }
        for (int p = 0; p < n; p++) {
            px[p] = minX + rng.nextDouble() * (maxX - minX);
            py[p] = minY + rng.nextDouble() * (maxY - minY);
            newWaypoint(p);
            speed[p] = rng.nextDouble() < vehFrac ? 8 + 6 * rng.nextDouble() : 1 + rng.nextDouble();
            attached[p] = nearestEdge(px[p], py[p]);
            host[p] = attached[p];
        }
    }

    private void newWaypoint(int p) {
        wx[p] = minX + rng.nextDouble() * (maxX - minX);
        wy[p] = minY + rng.nextDouble() * (maxY - minY);
    }

    int nearestEdge(double x, double y) {
        int best = -1; double bd = Double.MAX_VALUE;
        for (int e : edgeIds) {
            double d = dist(x, y, e);
            if (d < bd) { bd = d; best = e; }
        }
        return best;
    }

    double dist(double x, double y, int server) {
        double[] q = pos.get(server);
        return Math.hypot(x - q[0], y - q[1]);
    }

    /** Moves every patient for dt ms and updates the attachment; returns true if patient p changed Edge. */
    void move(double dtMs) {
        for (int p = 0; p < n; p++) {
            double step = speed[p] * mobScale * dtMs / 1000.0;
            while (step > 0) {
                double d = Math.hypot(wx[p] - px[p], wy[p] - py[p]);
                if (d <= step) { px[p] = wx[p]; py[p] = wy[p]; step -= d; newWaypoint(p); }
                else { px[p] += (wx[p] - px[p]) * step / d; py[p] += (wy[p] - py[p]) * step / d; step = 0; }
            }
            int e = nearestEdge(px[p], py[p]);
            if (e != attached[p] && dist(px[p], py[p], e) + hysteresis < dist(px[p], py[p], attached[p])) {
                attached[p] = e;
                epochHandovers[p]++;
                handovers++;
            }
        }
    }

    private double hop(double lat, double bw, double bytes) {
        return lat + bytes / bw;
    }

    /** Directed wired hops (from, to, latency, bandwidth) of the route between two servers. */
    private List<double[]> hops(int a, int b) {
        List<double[]> h = new ArrayList<>(3);
        if (a == b) return h;
        int ta = tier.get(a), tb = tier.get(b);
        if (ta == CLOUD || tb == CLOUD) {
            if (ta == CLOUD && tb == CLOUD) return h;
            if (ta == EDGE) h.add(new double[]{a, fogOf.get(a), efLat, efBw});
            if (ta == CLOUD) {
                int fb = fogOf.get(b);
                h.add(new double[]{a, fb, fcLat, fcBw});
                if (tb == EDGE) h.add(new double[]{fb, b, efLat, efBw});
            } else {
                h.add(new double[]{fogOf.get(a), b, fcLat, fcBw});
            }
        } else {
            int fa = fogOf.get(a), fb = fogOf.get(b);
            if (ta == EDGE) h.add(new double[]{a, fa, efLat, efBw});
            if (fa != fb) h.add(new double[]{fa, fb, ffLat, ffBw});
            if (tb == EDGE) h.add(new double[]{fb, b, efLat, efBw});
        }
        return h;
    }

    /**
     * One-way delay between two servers for a message of the given size sent at time now. If count, the bytes
     * are added to the backhaul; if reserve (and contention is on), the message takes its place in the link
     * queues; otherwise the delay is only a probe (it includes the current queueing but changes nothing).
     */
    double path(int a, int b, double bytes, double now, boolean count, boolean reserve) {
        return path(a, b, bytes, now, count, reserve, false);
    }

    private double path(int a, int b, double bytes, double now, boolean count, boolean reserve, boolean migration) {
        List<double[]> h = hops(a, b);
        double t = now;
        for (double[] l : h) {
            double tx = bytes / l[3];
            if (contention && migration && migPriority) {
                long key = ((long) (int) l[0] << 32) | ((int) l[1] & 0xffffffffL);
                tx = bytes / (l[3] * Math.max(1.0 - bgUtil, 0.05));
                double start = Math.max(t, busyMig.getOrDefault(key, 0.0));
                if (reserve) busyMig.put(key, start + tx);
                t = start;
            } else if (contention) {
                long key = ((long) (int) l[0] << 32) | ((int) l[1] & 0xffffffffL);
                background(key, l[3], Math.min(t, CloudSim.clock()));   // never generate bursts ahead of the clock
                double start = Math.max(t, busyUntil.getOrDefault(key, 0.0));
                if (reserve) { busyUntil.put(key, start + tx); queueWaitMs += start - t; }
                t = start;
            }
            t += tx + l[2];
        }
        if (count) backhaulBytes += (long) (bytes * h.size());
        return t - now;
    }

    /** Delay of a message sent now; an actual send (count) also takes its place in the link queues. */
    double path(int a, int b, double bytes, boolean count) {
        return path(a, b, bytes, CloudSim.clock(), count, count);
    }

    double wireless(double bytes) {
        return hop(wLat, wBw, bytes);
    }

    /** Delay from patient p to server s. */
    double up(int p, int s, double bytes, boolean count) {
        return wireless(bytes) + path(attached[p], s, bytes, count);
    }

    /** Server that runs the service of patient p at time now (the old host during a live pre-copy). */
    int serviceHost(int p, double now) {
        return liveMigration && now < precopyEnd[p] ? prevHost[p] : host[p];
    }

    /** Starts the migration of the service of patient p to server dest at time now (ignored if not possible). */
    boolean migrate(int p, int dest, double now) {
        if (dest == host[p] || now < migratingUntil[p]) return false;
        if (liveMigration) {
            double pre = path(host[p], dest, stateBytes, now, false, true, true);
            // the stop-and-copy happens in the future: it is only probed, because a reservation at now + pre would
            // block the queues of the links (single busyUntil per link) for the whole pre-copy
            double stop = path(host[p], dest, stateBytes * stopCopyFrac, now + pre, false, false, false);
            migrationBytes += (long) (stateBytes * (1 + stopCopyFrac));
            prevHost[p] = host[p];
            precopyEnd[p] = now + pre;
            migratingUntil[p] = now + pre + stop;
            host[p] = dest;
            epochMigrations[p]++;
            migrations++;
            return true;
        }
        double t = path(host[p], dest, stateBytes, now, false, true, true);
        migrationBytes += (long) stateBytes;
        migratingUntil[p] = now + t;
        host[p] = dest;
        epochMigrations[p]++;
        migrations++;
        return true;
    }
}
