# exp7 runner: keeps the PC awake (SetThreadExecutionState, no power-plan change) while
#  - campaign v3 (7 scenarios x seeds 2001-2010, 2 workers) -> results\exp7\campaign_v3.csv
#  - scalability (main_p25, main_p100; 5 rule policies, 1 worker) -> results\exp7\scalability.csv
#  - QMIX seeds 1, 2, 3 (1 JVM each) -> results\exp7\pilot_qmix_main_s<seed>
# run; ~6 JVMs at most. Log: results\win\exp7\run_exp7.log
$ErrorActionPreference = "Continue"
$P = (Resolve-Path "$PSScriptRoot\..\..\..").Path
$W = "$P\results\win\exp7"; $O = "$P\results\exp7"
$py = "$P\.venv\Scripts\python.exe"
$log = "$W\run_exp7.log"
function Write-Log($s) { "$(Get-Date -Format s) $s" | Out-File -Encoding utf8 -Append $log }
Add-Type -Namespace W7 -Name P -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[W7.P]::SetThreadExecutionState([uint32]"0x80000001") | Out-Null
Write-Log "exp7 start (pid $PID), keep-awake on"
$env:PATH = "C:\Program Files\Microsoft\jdk-21.0.13.103-hotspot\bin;C:\Program Files\Git\cmd;$env:PATH"
$env:PYTHONPATH = "$P\src\EhealthFog\python"; $env:PYTHONWARNINGS = "ignore"
$env:JAVA_TOOL_OPTIONS = "-XX:+UseParallelGC -XX:ParallelGCThreads=2 -Xms1500m"   # +20% throughput with 8 JVMs (benchmark 2026-12-17)

function Start-Py($argList, $name) {
    $p = Start-Process $py -WindowStyle Hidden -PassThru -WorkingDirectory $P -ArgumentList $argList `
        -RedirectStandardOutput "$O\$name.log" -RedirectStandardError "$O\$name.err"
    Write-Log "$name started (pid $($p.Id))"; return $p
}
$procs = @{}
$procs["campaign_v3"] = Start-Py "results\win\exp7\campaign_mobile_v3.py --out results\exp7\campaign_v3.csv --resume --jobs 4 --scenarios main bg0 bg0.8 dev2700 fastmob weakedge physionet5c" "campaign_v3"
$procs["scalability"] = Start-Py "results\win\exp7\campaign_mobile_v3.py --out results\exp7\scalability.csv --resume --jobs 1 --scenarios main_p25 main_p100 --policies ma_efm_routine ma_edge_followme fogR_local ca_fogfollowme local" "scalability"
foreach ($s in 1, 2, 3) {
    $out = "$O\pilot_qmix_main_s$s"
    if (Test-Path $out) { $old = "$O\paused_" + (Get-Date -Format yyyyMMdd_HHmm) + "_qmix_main_s$s"; Move-Item $out $old; Write-Log "previous $out moved to $old (QMIX restarts from zero)" }
    $procs["qmix_s$s"] = Start-Process powershell -WindowStyle Hidden -PassThru -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass",
        "-File", "`"$W\train_qmix_one.ps1`"", "-Seed", "$s", "-Out", "`"$out`"")
    Write-Log "qmix_s$s started (pid $($procs["qmix_s$s"].Id)) -> $out"
    Start-Sleep 20   # stagger the sacred run directories
}
while ($procs.Count -gt 0) {
    Start-Sleep 60
    foreach ($k in @($procs.Keys)) {
        if ($procs[$k].HasExited) { Write-Log "$k ended (exit $($procs[$k].ExitCode))"; $procs.Remove($k) }
    }
}
[W7.P]::SetThreadExecutionState([uint32]"0x80000000") | Out-Null
Write-Log "exp7 done, keep-awake off"
