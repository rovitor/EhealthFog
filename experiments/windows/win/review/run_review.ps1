# Review experiments (co-author review, Dec 2026). Keeps the PC awake (SetThreadExecutionState, no power-plan change)
# and runs four campaigns with 2 workers each (8 JVMs):
#   fresh    7 scenarios x seeds 3001-3010, key policies (independent test set for the frozen rules)
#   ablation 7 scenarios x seeds 2001-2010, the 8 ablation policies (all with the admission limit)
#   logs     main + physionet5c x seeds 2001-2010, all campaign_v3 policies (no uncapped routine passes), per-window files kept
#   mob1     main with mobility x1 x seeds 2001-2010, key policies
# Outputs: results\review\*.csv, per-window files in results\review\windows_*; log results\win\review\run_review.log
# Resume after an interruption: run this script again (every campaign uses --resume).
$ErrorActionPreference = "Continue"
$P = (Resolve-Path "$PSScriptRoot\..\..\..").Path
$W = "$P\results\win\review"; $O = "$P\results\review"
New-Item -ItemType Directory -Force $O | Out-Null
$py = "$P\.venv\Scripts\python.exe"
$log = "$W\run_review.log"
function Write-Log($s) { "$(Get-Date -Format s) $s" | Out-File -Encoding utf8 -Append $log }
Add-Type -Namespace RV -Name P -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[RV.P]::SetThreadExecutionState([uint32]"0x80000001") | Out-Null
Write-Log "review start (pid $PID), keep-awake on"
$env:PATH = "C:\Program Files\Microsoft\jdk-21.0.13.103-hotspot\bin;C:\Program Files\Git\cmd;$env:PATH"
$env:PYTHONPATH = "$P\src\EhealthFog\python"; $env:PYTHONWARNINGS = "ignore"
$env:JAVA_TOOL_OPTIONS = "-XX:+UseParallelGC -XX:ParallelGCThreads=2 -Xms1500m"

function Start-Py($argList, $name) {
    $p = Start-Process $py -WindowStyle Hidden -PassThru -WorkingDirectory $P -ArgumentList $argList `
        -RedirectStandardOutput "$O\$name.log" -RedirectStandardError "$O\$name.err"
    Write-Log "$name started (pid $($p.Id))"; return $p
}
$S = "results\win\review\campaign_review.py"
$KEY = "local ca_nomig ca_fogfollowme host_fogfollowme ma_edge_followme ma_efm_routine fogR_local"
$ABL = "host_followme_R host_fogfollowme_R ca_followme_R ca_fogfollowme_R efmR_nomig efmR_d03 efmR_d07 efmR_d10"
$SC7 = "main bg0 bg0.8 dev2700 fastmob weakedge physionet5c"
$F = "3001 3002 3003 3004 3005 3006 3007 3008 3009 3010"
$procs = @{}
$procs["fresh"] = Start-Py "$S --out results\review\fresh.csv --resume --jobs 2 --scenarios $SC7 --seeds $F --policies $KEY --skip-nocap ma_efm_routine --keep-windows results\review\windows_fresh" "fresh"
$procs["ablation"] = Start-Py "$S --out results\review\ablation.csv --resume --jobs 2 --scenarios $SC7 --policies $ABL" "ablation"
$procs["logs"] = Start-Py "$S --out results\review\logs.csv --resume --jobs 2 --scenarios main physionet5c --skip-nocap ma_efm_routine ma_efm_routine_q --keep-windows results\review\windows_logs" "logs"
$procs["mob1"] = Start-Py "$S --out results\review\mob1.csv --resume --jobs 2 --scenarios main_mob1 --policies $KEY --skip-nocap ma_efm_routine" "mob1"
while ($procs.Count -gt 0) {
    Start-Sleep 60
    foreach ($k in @($procs.Keys)) {
        if ($procs[$k].HasExited) { Write-Log "$k ended (exit $($procs[$k].ExitCode))"; $procs.Remove($k) }
    }
}
[RV.P]::SetThreadExecutionState([uint32]"0x80000000") | Out-Null
Write-Log "review done, keep-awake off"
