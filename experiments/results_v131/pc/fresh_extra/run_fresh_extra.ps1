# Extra policies on the fresh seeds 3001-3010 (7 scenarios x 10 seeds x 3 policies = 210 episodes).
# Calls the unmodified results\win\review\campaign_review.py with the environment of run_review.ps1. No power settings.
#   -Sanity : re-runs one fresh.csv row and one ablation.csv row, in parallel, into this folder
#   (none)  : the campaign -> results\review\fresh_extra.csv; run again to resume
param([switch]$Sanity)
$ErrorActionPreference = "Continue"
$P = (Resolve-Path "$PSScriptRoot\..\..\..\..").Path
$W = $PSScriptRoot; $O = "$P\results\review"
$py = "$P\.venv\Scripts\python.exe"
$env:PATH = "C:\Program Files\Microsoft\jdk-21.0.13.103-hotspot\bin;C:\Program Files\Git\cmd;$env:PATH"
$env:PYTHONPATH = "$P\src\EhealthFog\python"; $env:PYTHONWARNINGS = "ignore"
$env:JAVA_TOOL_OPTIONS = "-XX:+UseParallelGC -XX:ParallelGCThreads=2 -Xms1500m"
function Start-Py($argList, $log) {
    Start-Process $py -WindowStyle Hidden -PassThru -WorkingDirectory $P -ArgumentList "-u results\win\review\campaign_review.py $argList" `
        -RedirectStandardOutput "$log.log" -RedirectStandardError "$log.err"
}
if ($Sanity) {
    $a = Start-Py "--out `"$W\sanity_fresh.csv`" --jobs 1 --scenarios main --seeds 3001 --policies ma_efm_routine --skip-nocap ma_efm_routine" "$W\sanity_fresh"
    $b = Start-Py "--out `"$W\sanity_ablation.csv`" --jobs 1 --scenarios main --seeds 2001 --policies ca_followme_R" "$W\sanity_ablation"
    $a, $b | Wait-Process
} else {
    $a = Start-Py "--out results\review\fresh_extra.csv --resume --jobs 8 --seeds 3001 3002 3003 3004 3005 3006 3007 3008 3009 3010 --policies host_followme ca_followme ca_followme_R" "$O\fresh_extra"
    $a | Wait-Process
}
