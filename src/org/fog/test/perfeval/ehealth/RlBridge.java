package org.fog.test.perfeval.ehealth;

import java.io.PrintWriter;
import java.io.StringWriter;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.LinkedBlockingQueue;

import py4j.GatewayServer;

/**
 * Py4J entry point of the multi-agent environment. Python calls {@link #reset(String)} and
 * {@link #step(byte[])}; the simulation runs in its own thread and blocks at each decision epoch until Python
 * sends the joint action. One JVM hosts one environment; episodes are run one after the other in the same JVM
 * (static state of iFogSim and of Metrics is cleared by {@link RlStatics#reset()} before every episode).
 *
 * Start: java -cp ... org.fog.test.perfeval.ehealth.RlBridge [port]   (port 0 = any free port; the chosen
 * port is printed as "RLBRIDGE_READY <port>").
 */
public class RlBridge {

    private final LinkedBlockingQueue<byte[]> toPy = new LinkedBlockingQueue<>();
    private final LinkedBlockingQueue<byte[]> toSim = new LinkedBlockingQueue<>();
    private Thread sim;
    private volatile boolean simWaiting = false;

    /** Called by the simulation thread: publish a message and wait for the joint action. */
    byte[] exchange(byte[] msg) {
        try {
            simWaiting = true;
            toPy.put(msg);
            return toSim.take();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return new byte[0];
        } finally {
            simWaiting = false;
        }
    }

    /** Called by the simulation thread for the last message of an episode (no action expected). */
    void publish(byte[] msg) {
        toPy.add(msg);
    }

    /** Starts a new episode with key=value arguments separated by spaces; returns the first message. */
    public byte[] reset(String args) throws InterruptedException {
        abort();
        toPy.clear();
        toSim.clear();
        sim = new Thread(() -> {
            try {
                RlStatics.reset();
                String[] kv = args.trim().isEmpty() ? new String[0] : args.trim().split("\\s+");
                if (args.contains("scenario=mobile")) RlMobileScenario.build(kv, this);
                else RlScenario.build(kv, this);
                org.cloudbus.cloudsim.core.CloudSim.startSimulation();
            } catch (Throwable t) {
                StringWriter sw = new StringWriter();
                t.printStackTrace(new PrintWriter(sw));
                byte[] txt = sw.toString().getBytes(StandardCharsets.UTF_8);
                toPy.add(ByteBuffer.allocate(4 + txt.length).putInt(-1).put(txt).array());
            }
        }, "ifogsim-episode");
        sim.setDaemon(true);
        sim.start();
        return toPy.take();
    }

    /** Sends the joint action (one byte per agent) and returns the next message. */
    public byte[] step(byte[] actions) throws InterruptedException {
        if (actions == null || actions.length == 0) throw new IllegalArgumentException("empty action");
        toSim.put(actions);
        return toPy.take();
    }

    /** Ends the running episode, if any, and waits for its thread. */
    public void abort() throws InterruptedException {
        if (sim == null) return;
        if (sim.isAlive()) {
            toSim.put(new byte[0]);
            sim.join(30000);
        }
        sim = null;
    }

    /** Writes the per-tuple CSV files of the last episode (same format as EhealthFogV2). */
    public void writeCsv(String prefix) throws Exception {
        java.io.File p = new java.io.File(prefix).getParentFile();
        if (p != null) p.mkdirs();
        Metrics.writeCsv(prefix);
    }

    public static void main(String[] a) {
        int port = a.length > 0 ? Integer.parseInt(a[0]) : 0;
        GatewayServer g = new GatewayServer(new RlBridge(), port);
        g.start();
        System.out.println("RLBRIDGE_READY " + g.getListeningPort());
        System.out.flush();
        // exit when the Python parent dies (its end of stdin closes), so killed runs leave no JVM behind
        Thread w = new Thread(() -> {
            try { while (System.in.read() >= 0) { } } catch (Exception ignored) { }
            Runtime.getRuntime().halt(0);
        });
        w.setDaemon(true);
        w.start();
    }
}
