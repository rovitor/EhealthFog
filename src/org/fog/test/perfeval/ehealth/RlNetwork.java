package org.fog.test.perfeval.ehealth;

import java.io.BufferedReader;
import java.io.FileReader;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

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
 * Delays are computed hop by hop as latency + bytes / bandwidth (no link contention), along
 * patient -wireless- Edge -backhaul- Fog -metro- Fog -backhaul- Edge, and Fog -WAN- Cloud.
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
    final double[] migratingUntil;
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
        epochMigrations = new int[n]; epochHandovers = new int[n];
        rng = new Random(seed * 7919L + 17L);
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

    /** One-way delay between two servers for a message of the given size (adds backhaul bytes if count). */
    double path(int a, int b, double bytes, boolean count) {
        if (a == b) return 0.0;
        int ta = tier.get(a), tb = tier.get(b);
        double d = 0.0; int hops = 0;
        if (ta == CLOUD || tb == CLOUD) {
            int other = ta == CLOUD ? b : a;
            if (tier.get(other) == CLOUD) return 0.0;
            if (tier.get(other) == EDGE) { d += hop(efLat, efBw, bytes); hops++; }
            d += hop(fcLat, fcBw, bytes); hops++;
        } else {
            int fa = fogOf.get(a), fb = fogOf.get(b);
            if (ta == EDGE) { d += hop(efLat, efBw, bytes); hops++; }
            if (fa != fb) { d += hop(ffLat, ffBw, bytes); hops++; }
            if (tb == EDGE) { d += hop(efLat, efBw, bytes); hops++; }
        }
        if (count) backhaulBytes += (long) (bytes * hops);
        return d;
    }

    double wireless(double bytes) {
        return hop(wLat, wBw, bytes);
    }

    /** Delay from patient p to server s. */
    double up(int p, int s, double bytes, boolean count) {
        return wireless(bytes) + path(attached[p], s, bytes, count);
    }

    /** Starts the migration of the service of patient p to server dest at time now (ignored if not possible). */
    boolean migrate(int p, int dest, double now) {
        if (dest == host[p] || now < migratingUntil[p]) return false;
        double t = path(host[p], dest, stateBytes, false);
        migrationBytes += (long) stateBytes;
        migratingUntil[p] = now + t;
        host[p] = dest;
        epochMigrations[p]++;
        migrations++;
        return true;
    }
}
