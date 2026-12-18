# Queue for the physionet5c MAPPO retraining on Windows: seeds 1 and 2 in parallel, seed 3 when the first one ends.
# Keeps the PC awake only while it runs (SetThreadExecutionState, no change to the power plan).
# After each seed: copies its sacred run to OUT\sacred_run, summarize_sacred_mix.py, cap_train_eval.py.
$ErrorActionPreference = "Continue"
$P = (Resolve-Path "$PSScriptRoot\..\..").Path
$R = "$P\results"
$py = "$P\.venv\Scripts\python.exe"
$log = "$R\win\campaign_cap_physionet5c.log"
function Write-Log($s) { "$(Get-Date -Format s) $s" | Out-File -Encoding utf8 -Append $log }

Add-Type -Namespace W -Name P -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[W.P]::SetThreadExecutionState([uint32]"0x80000001") | Out-Null   # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
Write-Log "campaign start (pid $PID), keep-awake on"

function Start-Seed($s) {
    $out = "$R\pilot_cap_physionet5c_s$s"
    $p = Start-Process powershell -WindowStyle Hidden -PassThru -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass",
        "-File", "`"$R\win\train_one.ps1`"", "-Seed", "$s", "-Out", "`"$out`"")
    Write-Log "seed $s started (pid $($p.Id)) -> $out"
    return $p
}

function Complete-Seed($s) {
    $tag = "cap_physionet5c_s$s"; $out = "$R\pilot_$tag"
    $env:PATH = "C:\Program Files\Microsoft\jdk-21.0.13.103-hotspot\bin;C:\Program Files\Git\cmd;$env:PATH"
    $env:PYTHONPATH = "$P\src\EhealthFog\python"; $env:PYTHONWARNINGS = "ignore"
    $cfg = Get-ChildItem "$out", "$P\src\epymarl\results\sacred" -Recurse -Filter config.json -ErrorAction SilentlyContinue |
        Where-Object { $_.DirectoryName -notlike "*sacred_run*" } |
        Where-Object { $c = Get-Content $_.FullName -Raw | ConvertFrom-Json; $c.seed -eq $s -and $c.t_max -eq 300000 -and $c.local_results_path -eq $out } |
        Sort-Object LastWriteTime | Select-Object -Last 1
    if (-not $cfg) { Write-Log "seed ${s}: no sacred config found"; return }
    if (Test-Path "$out\sacred_run") { Remove-Item -Recurse -Force "$out\sacred_run" }
    Copy-Item -Recurse $cfg.DirectoryName "$out\sacred_run"
    Write-Log "seed ${s}: sacred run $($cfg.DirectoryName) -> $out\sacred_run"
    Set-Location $P
    cmd /c "`"$py`" results\summarize_sacred_mix.py `"$out\sacred_run\metrics.json`" `"$out\summary.csv`" > `"$out\summary.log`" 2>&1"
    Write-Log "seed ${s}: summary exit $LASTEXITCODE"
    cmd /c "`"$py`" results\cap_train_eval.py $tag results\pilot_$tag physionet5c > `"$R\cap_train_${tag}_eval.log`" 2>&1"
    Write-Log "seed ${s}: cap_train_eval exit $LASTEXITCODE"
}

$running = @{ 1 = (Start-Seed 1); 2 = (Start-Seed 2) }
$queue = [System.Collections.Generic.Queue[int]]::new(); $queue.Enqueue(3)
while ($running.Count -gt 0) {
    Start-Sleep 60
    foreach ($s in @($running.Keys)) {
        if ($running[$s].HasExited) {
            Write-Log "seed $s training ended"
            $running.Remove($s)
            if ($queue.Count -gt 0) { $n = $queue.Dequeue(); $running[$n] = (Start-Seed $n) }
            Complete-Seed $s
        }
    }
}
[W.P]::SetThreadExecutionState([uint32]"0x80000000") | Out-Null
Write-Log "campaign done, keep-awake off"
