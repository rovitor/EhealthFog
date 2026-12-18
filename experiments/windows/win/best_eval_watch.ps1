# Extra post-processing (added after launch, the queue script is untouched): for each seed, once
# campaign_cap_physionet5c.ps1 has logged "seed N: cap_train_eval exit", evaluates the saved checkpoint closest to the
# best test point (lowest test_critical_mean_ms among test points with t >= 10000 whose miss rate is within 0.03 of the
# lowest miss rate) with results\win\cap_train_eval_step.py, tag cap_physionet5c_sN_best<step>, same CSV.
$ErrorActionPreference = "Continue"
$P = (Resolve-Path "$PSScriptRoot\..\..").Path
$R = "$P\results"
$py = "$P\.venv\Scripts\python.exe"
$clog = "$R\win\campaign_cap_physionet5c.log"
$log = "$R\win\best_eval_watch.log"
function Write-Log($s) { "$(Get-Date -Format s) $s" | Out-File -Encoding utf8 -Append $log }
$env:PATH = "C:\Program Files\Microsoft\jdk-21.0.13.103-hotspot\bin;C:\Program Files\Git\cmd;$env:PATH"
$env:PYTHONPATH = "$P\src\EhealthFog\python"; $env:PYTHONWARNINGS = "ignore"
Write-Log "watcher start (pid $PID)"
$todo = [System.Collections.ArrayList]@(1, 2, 3)
while ($todo.Count -gt 0) {
    Start-Sleep 120
    $c = if (Test-Path $clog) { Get-Content $clog -Raw } else { "" }
    foreach ($s in @($todo)) {
        if ($c -notmatch "seed ${s}: cap_train_eval exit") { continue }
        $todo.Remove($s)
        $tag = "cap_physionet5c_s$s"; $out = "$R\pilot_$tag"
        $m = Get-Content "$out\sacred_run\metrics.json" -Raw | ConvertFrom-Json
        $T = $m.test_critical_mean_ms_mean.steps; $C = $m.test_critical_mean_ms_mean.values; $M = $m.test_deadline_miss_rate_mean.values
        $idx = 0..($T.Count - 1) | Where-Object { $T[$_] -ge 10000 }
        $mmin = ($idx | ForEach-Object { $M[$_] } | Measure-Object -Minimum).Minimum
        $best = $idx | Where-Object { $M[$_] -le $mmin + 0.03 } | Sort-Object { $C[$_] } | Select-Object -First 1
        $saved = Get-ChildItem "$out\models\*\*" -Directory | Where-Object { $_.Name -match '^\d+$' -and [int]$_.Name -ge 10000 } | ForEach-Object { [int]$_.Name }
        $step = $saved | Sort-Object { [math]::Abs($_ - $T[$best]) } | Select-Object -First 1
        Write-Log "seed ${s}: best test t=$($T[$best]) crit $([math]::Round($C[$best],2)) ms miss $([math]::Round($M[$best],4)) (min miss $([math]::Round($mmin,4))) -> checkpoint $step"
        Set-Location $P
        cmd /c "`"$py`" results\win\cap_train_eval_step.py ${tag}_best$step results\pilot_$tag physionet5c $step > `"$R\cap_train_${tag}_best${step}_eval.log`" 2>&1"
        Write-Log "seed ${s}: best eval exit $LASTEXITCODE"
    }
}
Write-Log "watcher done"
