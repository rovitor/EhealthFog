package org.fog.test.perfeval.ehealth;

import java.util.ArrayList;
import java.util.Calendar;
import java.util.HashMap;
import java.util.LinkedList;
import java.util.List;
import java.util.Map;

import org.cloudbus.cloudsim.Host;
import org.cloudbus.cloudsim.Log;
import org.cloudbus.cloudsim.Pe;
import org.cloudbus.cloudsim.VmSchedulerTimeShared;
import org.cloudbus.cloudsim.core.CloudSim;
import org.cloudbus.cloudsim.power.PowerHost;
import org.cloudbus.cloudsim.provisioners.BwProvisionerSimple;
import org.cloudbus.cloudsim.provisioners.PeProvisionerSimple;
import org.cloudbus.cloudsim.provisioners.RamProvisionerSimple;
import org.fog.application.AppModule;
import org.fog.application.Application;
import org.fog.entities.Actuator;
import org.fog.entities.FogBroker;
import org.fog.entities.FogDevice;
import org.fog.entities.FogDeviceCharacteristics;
import org.fog.entities.Sensor;
import org.fog.placement.ModuleMapping;
import org.fog.placement.ModulePlacement;
import org.fog.placement.ModulePlacementMapping;
import org.fog.policy.AppModuleAllocationPolicy;
import org.fog.utils.Config;
import org.fog.utils.FogLinearPowerModel;
import org.fog.utils.FogUtils;

import org.fog.test.perfeval.ehealth.CriticalityAwareFogDevice.Policy;
import org.fog.test.perfeval.ehealth.CriticalityAwareFogDevice.Role;

/**
 * Phase B scenario: mobile patients in the Melbourne CBD (EUA topology) with Edge servers, Fog nodes and the
 * Cloud, and logical migration of each patient's analysis service (see RlNetwork). The patient device plays the
 * role of the bedside gateway of the Sensors paper and runs the same application with the same workload.
 *
 * Arguments (key=value), besides those of RlScenario (patients, load, anomaly, seed, criticalMI, threshold,
 * fogThreshold, window, simTime, warmup, epoch, deadline, drainCap): eua (CSV path), fogs (number of proxies
 * used, 1-12), devMips, edgeServerMips, fogMips, vehFrac, mobScale, stateBytes, wLat, wBw, efLat, efBw, ffLat,
 * ffBw, fcLat, fcBw, hysteresis, contention (0/1: FIFO queues on the wired links, see RlNetwork),
 * bgUtil and bgBurst (background traffic on the wired links, with contention), migPriority (0/1: windows before
 * migrations), liveMigration (0/1: pre-copy) and stopCopyFrac, see RlNetwork.
 */
public final class RlMobileScenario {

    private RlMobileScenario() {}

    static void build(String[] args, RlBridge bridge) throws Exception {
        Map<String, String> a = new HashMap<>();
        for (String s : args) { String[] kv = s.split("=", 2); a.put(kv[0], kv.length > 1 ? kv[1] : ""); }
        int patients = Integer.parseInt(a.getOrDefault("patients", "50"));
        int fogs = Integer.parseInt(a.getOrDefault("fogs", "12"));
        long devMips = Long.parseLong(a.getOrDefault("devMips", "3000"));
        long edgeMips = Long.parseLong(a.getOrDefault("edgeServerMips", "6000"));
        long fogMips = Long.parseLong(a.getOrDefault("fogMips", "10000"));
        EhealthFogV2.CRITICAL_MI = Double.parseDouble(a.getOrDefault("criticalMI", "10000"));
        double anomaly = Double.parseDouble(a.getOrDefault("anomaly", "0.05"));
        double load = Double.parseDouble(a.getOrDefault("load", "1.0"));
        long seed = Long.parseLong(a.getOrDefault("seed", "1"));
        double simTime = Double.parseDouble(a.getOrDefault("simTime", "10000"));
        double warmup = Double.parseDouble(a.getOrDefault("warmup", "1000"));
        double drainCap = Double.parseDouble(a.getOrDefault("drainCap", "2000"));

        CriticalityAwareFogDevice.POLICY = Policy.LOCAL;
        CriticalityAwareFogDevice.THRESHOLD = Double.parseDouble(a.getOrDefault("threshold", "0.7"));
        CriticalityAwareFogDevice.WINDOW_MS = Double.parseDouble(a.getOrDefault("window", "100"));
        CriticalityAwareFogDevice.FOG_THRESHOLD = Double.parseDouble(a.getOrDefault("fogThreshold", "0.8"));
        Metrics.WARMUP_MS = warmup;
        Metrics.GEN_END_MS = simTime;
        Metrics.ANOMALY = anomaly;
        Metrics.LABEL_SEED = seed;
        Metrics.HISTORY_FRACTION = EhealthFogV2.HISTORY_SEL;
        Config.MAX_SIMULATION_TIME = (int) (simTime + drainCap + 1000);
        RlMobileDevice.TARGET = new int[patients];
        boolean normalOffload = Integer.parseInt(a.getOrDefault("normalOffload", "0")) != 0;
        RlMobileDevice.NTARGET = normalOffload ? new int[patients] : new int[0];
        RlMobileDevice.ROUTINE_CAP = Integer.parseInt(a.getOrDefault("routineCap", "0"));
        RlMobileDevice.ROUTINE_CAP_PER_KMIPS = Double.parseDouble(a.getOrDefault("routineCapPerKmips", "0"));
        RlMobileDevice.REJECT_RTT = Integer.parseInt(a.getOrDefault("rejectRtt", "0"));
        RlMobileDevice.REFUSED.clear();

        RlNetwork net = new RlNetwork(patients, seed);
        net.wLat = d(a, "wLat", net.wLat); net.wBw = d(a, "wBw", net.wBw);
        net.efLat = d(a, "efLat", net.efLat); net.efBw = d(a, "efBw", net.efBw);
        net.ffLat = d(a, "ffLat", net.ffLat); net.ffBw = d(a, "ffBw", net.ffBw);
        net.fcLat = d(a, "fcLat", net.fcLat); net.fcBw = d(a, "fcBw", net.fcBw);
        net.stateBytes = d(a, "stateBytes", net.stateBytes);
        net.contention = Integer.parseInt(a.getOrDefault("contention", "0")) != 0;
        net.bgUtil = d(a, "bgUtil", net.bgUtil); net.bgBurst = d(a, "bgBurst", net.bgBurst);
        net.migPriority = Integer.parseInt(a.getOrDefault("migPriority", "0")) != 0;
        net.liveMigration = Integer.parseInt(a.getOrDefault("liveMigration", "0")) != 0;
        net.stopCopyFrac = d(a, "stopCopyFrac", net.stopCopyFrac);
        net.hysteresis = d(a, "hysteresis", net.hysteresis);
        net.mobScale = d(a, "mobScale", 1.0);
        RlNetwork.CURRENT = net;

        Log.disable();
        CloudSim.init(1, Calendar.getInstance(), false);
        FogBroker broker = new FogBroker("broker");
        List<FogDevice> devices = new ArrayList<>();
        List<Sensor> sensors = new ArrayList<>();
        List<Actuator> actuators = new ArrayList<>();

        // ---- servers from the EUA file: level 0 = Cloud, 1 = Fog (proxies), 2 = Edge servers (gateways) ----
        List<double[]> eua = RlNetwork.readEua(a.getOrDefault("eua", "dataset/edgeResources-melbCBD.csv"));
        Map<Integer, RlMobileDevice> byEuaId = new HashMap<>();
        List<String> serverNames = new ArrayList<>();
        RlMobileDevice cloud = null;
        for (int lvl = 0; lvl <= 2; lvl++) {
            for (double[] r : eua) {
                if ((int) r[3] != lvl) continue;
                int id = (int) r[0], parent = (int) r[4];
                if (lvl == 1 && id > fogs) continue;
                if (lvl == 2 && !byEuaId.containsKey(parent)) continue;
                RlMobileDevice dv;
                if (lvl == 0) {
                    dv = device("cloud", 44800, 40000, 100, 10000, 0, 0.01, 16.48, 13.32, Role.CLOUD, -1);
                    dv.setParentId(-1);
                    cloud = dv;
                    net.addServer(dv.getId(), RlNetwork.CLOUD, -1, r[1], r[2]);
                } else if (lvl == 1) {
                    dv = device("Fog_" + id, fogMips, 8192, 10000, 10000, 1, 0.0, 107.339, 83.4333, Role.FOG, -1);
                    dv.setParentId(cloud.getId());
                    dv.setUplinkLatency(net.fcLat);
                    net.addServer(dv.getId(), RlNetwork.FOG, dv.getId(), r[1], r[2]);
                } else {
                    RlMobileDevice f = byEuaId.get(parent);
                    dv = device("Edge_" + id, edgeMips, 4096, 10000, 10000, 2, 0.0, 107.339, 83.4333, Role.FOG, -1);
                    dv.setParentId(f.getId());
                    dv.setUplinkLatency(net.efLat);
                    net.addServer(dv.getId(), RlNetwork.EDGE, f.getId(), r[1], r[2]);
                }
                byEuaId.put(id, dv);
                devices.add(dv);
                if (lvl > 0) serverNames.add(dv.getName());
            }
        }
        net.initPatients(d(a, "vehFrac", 0.5));

        // anomalyTrace=<file>: criticality labels read from recorded beat annotations (RlTraceSensor) instead of p
        String trace = a.get("anomalyTrace");
        if (trace != null) { RlTraceSensor.load(trace); RlTraceSensor.setTargetRate(d(a, "anomalyTraceRate", 0), d(a, "anomalyTraceClip", 0)); }
        // ---- patients: device (the gateway of the Sensors paper), sensors and alarm ----
        RlMobileDevice[] devs = new RlMobileDevice[patients];
        for (int i = 0; i < patients; i++) {
            RlMobileDevice dv = device("Dev_Paciente_" + i, devMips, 2048, 10000, 10000, 3, 0.0, 87.53, 82.44, Role.EDGE, i);
            dv.setParentId(net.attached[i]);
            dv.setUplinkLatency(net.wLat);
            devices.add(dv);
            devs[i] = dv;
            net.device[i] = dv.getId();
            Sensor ecg = trace != null
                    ? new RlTraceSensor("Sensor_ECG_" + i, "ECG", broker.getId(), EhealthFogV2.APP,
                        new SeededExponentialDistribution(EhealthFogV2.ECG_MEAN_MS / load, seed * 100003L + 2L * i), i, 0, seed)
                    : new TrackedSensor("Sensor_ECG_" + i, "ECG", broker.getId(), EhealthFogV2.APP,
                        new SeededExponentialDistribution(EhealthFogV2.ECG_MEAN_MS / load, seed * 100003L + 2L * i), i, 0);
            ecg.setGatewayDeviceId(dv.getId());
            ecg.setLatency(1.0);
            Sensor oxi = trace != null
                    ? new RlTraceSensor("Sensor_Oximetro_" + i, "OXIMETRO", broker.getId(), EhealthFogV2.APP,
                        new SeededExponentialDistribution(EhealthFogV2.OXI_MEAN_MS / load, seed * 100003L + 2L * i + 1), i, 1, seed)
                    : new TrackedSensor("Sensor_Oximetro_" + i, "OXIMETRO", broker.getId(), EhealthFogV2.APP,
                        new SeededExponentialDistribution(EhealthFogV2.OXI_MEAN_MS / load, seed * 100003L + 2L * i + 1), i, 1);
            oxi.setGatewayDeviceId(dv.getId());
            oxi.setLatency(1.0);
            Actuator alarm = new Actuator("Alarma_" + i, broker.getId(), EhealthFogV2.APP, "ALARMA_EMERGENCIA");
            alarm.setGatewayDeviceId(dv.getId());
            alarm.setLatency(1.0);
            sensors.add(ecg); sensors.add(oxi); actuators.add(alarm);
        }

        Application app = EhealthFogV2.createApplication(broker.getId(), anomaly, seed);
        app.setUserId(broker.getId());
        RlMobileController controller = new RlMobileController("rl-mobile-controller", devices, sensors, actuators,
                bridge, net, devs);
        controller.epochMs = d(a, "epoch", 50.0);
        controller.deadlineMs = d(a, "deadline", 20.0);
        controller.drainCapMs = drainCap;

        ModuleMapping mapping = ModuleMapping.createModuleMapping();
        for (int i = 0; i < patients; i++) {
            String e = "Dev_Paciente_" + i;
            mapping.addModuleToDevice("client", e);
            mapping.addModuleToDevice("Filtering_Module", e);
            mapping.addModuleToDevice("Routine_Module", e);
            mapping.addModuleToDevice("Analysis_Module", e);
        }
        for (String s : serverNames) {
            mapping.addModuleToDevice("Analysis_Module", s);
            if (normalOffload) mapping.addModuleToDevice("Routine_Module", s);
        }
        mapping.addModuleToDevice("Analysis_Module", "cloud");
        mapping.addModuleToDevice("Storage_Module", "cloud");
        ModulePlacement placement = new ModulePlacementMapping(devices, app, mapping);
        for (FogDevice dv : devices) {
            List<AppModule> mods = placement.getDeviceToModuleMap().get(dv.getId());
            if (mods == null) continue;
            for (AppModule m : mods) dv.getVmAllocationPolicy().deallocateHostForVm(m);
        }
        for (FogDevice dv : devices) {
            Role r = ((CriticalityAwareFogDevice) dv).getRole();
            int expected = r == Role.EDGE ? 4 : r == Role.CLOUD ? 2 : normalOffload ? 2 : 1;
            List<AppModule> mods = placement.getDeviceToModuleMap().get(dv.getId());
            int got = mods == null ? 0 : mods.size();
            if (got != expected)
                throw new IllegalStateException("PLACEMENT ERROR: " + dv.getName() + " has " + got + " modules, expected " + expected);
        }
        controller.submitApplication(app, placement);
    }

    private static double d(Map<String, String> a, String k, double def) {
        return a.containsKey(k) ? Double.parseDouble(a.get(k)) : def;
    }

    static RlMobileDevice device(String name, long mips, int ram, long upBw, long downBw, int level,
            double ratePerMips, double busyPower, double idlePower, Role role, int patient) throws Exception {
        List<Pe> peList = new ArrayList<>();
        peList.add(new Pe(0, new PeProvisionerSimple(mips)));
        PowerHost host = new PowerHost(FogUtils.generateEntityId(), new RamProvisionerSimple(ram),
                new BwProvisionerSimple(10000), 1000000, peList, new VmSchedulerTimeShared(peList),
                new FogLinearPowerModel(busyPower, idlePower));
        List<Host> hostList = new ArrayList<>();
        hostList.add(host);
        FogDeviceCharacteristics ch = new FogDeviceCharacteristics("x86", "Linux", "Xen", host, 10.0, 3.0, 0.05, 0.001, 0.0);
        RlMobileDevice dv = new RlMobileDevice(name, ch, new AppModuleAllocationPolicy(hostList),
                new LinkedList<>(), 10.0, upBw, downBw, 0, ratePerMips, role, patient);
        dv.setLevel(level);
        return dv;
    }
}
