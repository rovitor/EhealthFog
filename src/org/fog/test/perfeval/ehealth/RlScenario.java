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
 * Phase A scenario for multi-agent RL: the hospital ward of the Sensors paper (EhealthFogV2), with one agent per
 * patient deciding where the critical analysis of its gateway runs. Topology, workload, application and
 * placement are those of EhealthFogV2 (same constants, same seeds); only the device class and the controller
 * change. Arguments (key=value): patients, edgeMips (number or "hetero"), anomaly, load, seed, criticalMI,
 * fogMips, threshold, fogThreshold, window, simTime, warmup, epoch (ms), deadline (ms), drainCap (ms).
 */
public final class RlScenario {

    private RlScenario() {}

    static void build(String[] args, RlBridge bridge) throws Exception {
        Map<String, String> a = new HashMap<>();
        for (String s : args) { String[] kv = s.split("=", 2); a.put(kv[0], kv.length > 1 ? kv[1] : ""); }
        int patients = Integer.parseInt(a.getOrDefault("patients", "50"));
        String edgeMips = a.getOrDefault("edgeMips", "3000");
        EhealthFogV2.CRITICAL_MI = Double.parseDouble(a.getOrDefault("criticalMI", "10000"));
        long fogMips = Long.parseLong(a.getOrDefault("fogMips", "10000"));
        double anomaly = Double.parseDouble(a.getOrDefault("anomaly", "0.05"));
        double load = Double.parseDouble(a.getOrDefault("load", "1.0"));
        long seed = Long.parseLong(a.getOrDefault("seed", "1"));
        double simTime = Double.parseDouble(a.getOrDefault("simTime", "10000"));
        double warmup = Double.parseDouble(a.getOrDefault("warmup", "1000"));
        double drainCap = Double.parseDouble(a.getOrDefault("drainCap", "2000"));

        CriticalityAwareFogDevice.POLICY = Policy.LOCAL;   // RlFogDevice takes the decision
        CriticalityAwareFogDevice.THRESHOLD = Double.parseDouble(a.getOrDefault("threshold", "0.7"));
        CriticalityAwareFogDevice.WINDOW_MS = Double.parseDouble(a.getOrDefault("window", "100"));
        CriticalityAwareFogDevice.FOG_THRESHOLD = Double.parseDouble(a.getOrDefault("fogThreshold", "0.8"));
        Metrics.WARMUP_MS = warmup;
        Metrics.GEN_END_MS = simTime;
        Metrics.ANOMALY = anomaly;
        Metrics.LABEL_SEED = seed;
        Metrics.HISTORY_FRACTION = EhealthFogV2.HISTORY_SEL;
        Config.MAX_SIMULATION_TIME = (int) (simTime + drainCap + 1000);
        RlFogDevice.ACTIONS = new int[patients];

        Log.disable();
        CloudSim.init(1, Calendar.getInstance(), false);
        FogBroker broker = new FogBroker("broker");
        List<FogDevice> devices = new ArrayList<>();
        List<Sensor> sensors = new ArrayList<>();
        List<Actuator> actuators = new ArrayList<>();

        RlFogDevice cloud = device("cloud", 44800, 40000, 100, 10000, 0, 0.01, 16.48, 13.32, Role.CLOUD, -1);
        cloud.setParentId(-1);
        devices.add(cloud);
        RlFogDevice fog = device("FogServer_Hospital", fogMips, 8192, 10000, 10000, 1, 0.0, 107.339, 83.4333, Role.FOG, -1);
        fog.setParentId(cloud.getId());
        fog.setUplinkLatency(100.0);
        devices.add(fog);

        int[] heteroMips = {2500, 3000, 4000};
        RlFogDevice[] edges = new RlFogDevice[patients];
        for (int i = 0; i < patients; i++) {
            long mips = edgeMips.equals("hetero") ? heteroMips[i % heteroMips.length] : Long.parseLong(edgeMips);
            RlFogDevice edge = device("Edge_Paciente_" + i, mips, 2048, 10000, 10000, 2, 0.0, 87.53, 82.44, Role.EDGE, i);
            edge.setParentId(fog.getId());
            edge.setUplinkLatency(2.0);
            devices.add(edge);
            edges[i] = edge;
            Sensor ecg = new TrackedSensor("Sensor_ECG_" + i, "ECG", broker.getId(), EhealthFogV2.APP,
                    new SeededExponentialDistribution(EhealthFogV2.ECG_MEAN_MS / load, seed * 100003L + 2L * i), i, 0);
            ecg.setGatewayDeviceId(edge.getId());
            ecg.setLatency(1.0);
            Sensor oxi = new TrackedSensor("Sensor_Oximetro_" + i, "OXIMETRO", broker.getId(), EhealthFogV2.APP,
                    new SeededExponentialDistribution(EhealthFogV2.OXI_MEAN_MS / load, seed * 100003L + 2L * i + 1), i, 1);
            oxi.setGatewayDeviceId(edge.getId());
            oxi.setLatency(1.0);
            Actuator alarm = new Actuator("Alarma_" + i, broker.getId(), EhealthFogV2.APP, "ALARMA_EMERGENCIA");
            alarm.setGatewayDeviceId(edge.getId());
            alarm.setLatency(1.0);
            sensors.add(ecg); sensors.add(oxi); actuators.add(alarm);
        }

        Application app = EhealthFogV2.createApplication(broker.getId(), anomaly, seed);
        app.setUserId(broker.getId());

        RlController controller = new RlController("rl-controller", devices, sensors, actuators, bridge, edges, fog);
        controller.epochMs = Double.parseDouble(a.getOrDefault("epoch", "50"));
        controller.deadlineMs = Double.parseDouble(a.getOrDefault("deadline", "20"));
        controller.drainCapMs = drainCap;

        ModuleMapping mapping = ModuleMapping.createModuleMapping();
        for (int i = 0; i < patients; i++) {
            String e = "Edge_Paciente_" + i;
            mapping.addModuleToDevice("client", e);
            mapping.addModuleToDevice("Filtering_Module", e);
            mapping.addModuleToDevice("Routine_Module", e);
            mapping.addModuleToDevice("Analysis_Module", e);
        }
        mapping.addModuleToDevice("Analysis_Module", "FogServer_Hospital");
        mapping.addModuleToDevice("Storage_Module", "cloud");
        ModulePlacement placement = new ModulePlacementMapping(devices, app, mapping);
        // same fix as EhealthFogV2: undo the admission-time creation of every module
        for (FogDevice d : devices) {
            List<AppModule> mods = placement.getDeviceToModuleMap().get(d.getId());
            if (mods == null) continue;
            for (AppModule m : mods) d.getVmAllocationPolicy().deallocateHostForVm(m);
        }
        for (FogDevice d : devices) {
            Role r = ((CriticalityAwareFogDevice) d).getRole();
            int expected = r == Role.EDGE ? 4 : 1;
            List<AppModule> mods = placement.getDeviceToModuleMap().get(d.getId());
            int got = mods == null ? 0 : mods.size();
            if (got != expected)
                throw new IllegalStateException("PLACEMENT ERROR: " + d.getName() + " has " + got + " modules, expected " + expected);
        }
        controller.submitApplication(app, placement);
    }

    static RlFogDevice device(String name, long mips, int ram, long upBw, long downBw, int level,
            double ratePerMips, double busyPower, double idlePower, Role role, int patient) throws Exception {
        List<Pe> peList = new ArrayList<>();
        peList.add(new Pe(0, new PeProvisionerSimple(mips)));
        PowerHost host = new PowerHost(FogUtils.generateEntityId(), new RamProvisionerSimple(ram),
                new BwProvisionerSimple(10000), 1000000, peList, new VmSchedulerTimeShared(peList),
                new FogLinearPowerModel(busyPower, idlePower));
        List<Host> hostList = new ArrayList<>();
        hostList.add(host);
        FogDeviceCharacteristics ch = new FogDeviceCharacteristics("x86", "Linux", "Xen", host, 10.0, 3.0, 0.05, 0.001, 0.0);
        RlFogDevice d = new RlFogDevice(name, ch, new AppModuleAllocationPolicy(hostList),
                new LinkedList<>(), 10.0, upBw, downBw, 0, ratePerMips, role, patient);
        d.setLevel(level);
        return d;
    }
}
