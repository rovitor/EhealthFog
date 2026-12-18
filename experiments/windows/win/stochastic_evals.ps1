# Stochastic evaluations (physionet5c + CAP, seeds 2001-2010) -> results\cap_train_eval_stochastic.csv, one at a time:
# s1@277800, s2@277800, s2@51000 now; s3 (last checkpoint) once the queue and the best-checkpoint watcher are done with it.
$ErrorActionPreference = "Continue"
$P = (Resolve-Path "$PSScriptRoot\..\..").Path
$R = "$P\results"
$py = "$P\.venv\Scripts\python.exe"
$log = "$R\win\stochastic_evals.log"
function Write-Log($s) { "$(Get-Date -Format s) $s" | Out-File -Encoding utf8 -Append $log }
$env:PATH = "C:\Program Files\Microsoft\jdk-21.0.13.103-hotspot\bin;C:\Program Files\Git\cmd;$env:PATH"
$env:PYTHONPATH = "$P\src\EhealthFog\python"; $env:PYTHONWARNINGS = "ignore"
Set-Location $P
function Invoke-Eval($tag, $pilot, $step) {
    Write-Log "start $tag @ $step"
    cmd /c "`"$py`" results\win\cap_train_eval_stochastic.py $tag $pilot physionet5c $step > `"$R\cap_train_${tag}_stochastic_eval.log`" 2>&1"
    Write-Log "end $tag @ $step exit $LASTEXITCODE"
}
Write-Log "runner start (pid $PID)"
Invoke-Eval "cap_physionet5c_s1" "results\pilot_cap_physionet5c_s1" 277800
Invoke-Eval "cap_physionet5c_s2" "results\pilot_cap_physionet5c_s2" 277800
Invoke-Eval "cap_physionet5c_s2_best51000" "results\pilot_cap_physionet5c_s2" 51000
while ((Get-Content "$R\win\best_eval_watch.log" -Raw) -notmatch "seed 3: best eval exit") { Start-Sleep 120 }
Invoke-Eval "cap_physionet5c_s3" "results\pilot_cap_physionet5c_s3" ""
Write-Log "runner done"
