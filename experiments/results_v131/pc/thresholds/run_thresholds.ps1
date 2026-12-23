# Threshold check (Dec 2026): 420 episodes, 8 workers (8 JVMs). Keeps the PC awake while it runs (SetThreadExecutionState
# of this process, no power-plan change). Resume: run this script again. Extra arguments go to thresholds.py.
$ErrorActionPreference = "Continue"
$P = (Resolve-Path "$PSScriptRoot\..\..\..\..").Path; $W = $PSScriptRoot
function Write-Log($s) { "$(Get-Date -Format s) $s" | Out-File -Encoding utf8 -Append "$W\run_thresholds.log" }
Add-Type -Namespace RV -Name P -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[RV.P]::SetThreadExecutionState([uint32]"0x80000001") | Out-Null
$env:PATH = "C:\Program Files\Microsoft\jdk-21.0.13.103-hotspot\bin;C:\Program Files\Git\cmd;$env:PATH"
$env:PYTHONPATH = "$P\src\EhealthFog\python"; $env:PYTHONWARNINGS = "ignore"
$env:JAVA_TOOL_OPTIONS = "-XX:+UseParallelGC -XX:ParallelGCThreads=2 -Xms1500m"
$p = Start-Process "$P\.venv\Scripts\python.exe" -WindowStyle Hidden -PassThru -WorkingDirectory $P `
    -ArgumentList "results\win\review\thresholds\thresholds.py --out results\win\review\thresholds\thresholds.csv --jobs 8 $args" `
    -RedirectStandardOutput "$W\thresholds.log" -RedirectStandardError "$W\thresholds.err"
$null = $p.Handle
Write-Log "started (runner $PID, python $($p.Id)) $args"
$p.WaitForExit()
Write-Log "ended (exit $($p.ExitCode))"
