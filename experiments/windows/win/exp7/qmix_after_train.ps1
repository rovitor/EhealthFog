# After QMIX seed $Seed finishes: copy its sacred run into the pilot and run qmix_eval.py (main, seeds 2001-2010).
param([int]$Seed, [int]$SacredId, [string]$Extra = "")
$P = "C:\Users\LABORATORIO\Documents\Rommel\A_FutureInternet_MADRL_Movilidad"; $O = "$P\results\exp7"
$env:Path = "C:\Program Files\Microsoft\jdk-21.0.13.103-hotspot\bin;C:\Program Files\Git\cmd;" + $env:Path
$env:PYTHONPATH = "$P\src\EhealthFog\python"; $env:PYTHONWARNINGS = "ignore"
$env:JAVA_TOOL_OPTIONS = "-XX:+UseParallelGC -XX:ParallelGCThreads=2 -Xms1500m"
Add-Type -Namespace W7E -Name P -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[W7E.P]::SetThreadExecutionState([uint32]"0x80000001") | Out-Null   # keep awake (no power-plan change) until this script ends
$pilot = "$O\pilot_qmix_main_s$Seed"
while (-not (Select-String -Path "$pilot\status.txt" -Pattern "^END" -Quiet)) { Start-Sleep 60 }
Copy-Item -Recurse -Force "$P\src\epymarl\results\sacred\qmix\ehealth_marl.epymarl_gym-ehealth-mobile-v0\$SacredId" "$pilot\sacred_run"
Set-Location $P
$runs = @(@("s${Seed}_final", "")) ; foreach ($st in ($Extra -split ",")) { if ($st) { $runs += ,@("s${Seed}_$st", $st) } }
foreach ($r in $runs) {
  Add-Content "$O\qmix_eval_runs.log" "$(Get-Date -Format s) start $($r[0]) step=$($r[1])"
  cmd /c "`"$P\.venv\Scripts\python.exe`" results\win\exp7\qmix_eval.py $($r[0]) results\exp7\pilot_qmix_main_s$Seed $($r[1]) > `"$O\qmix_eval_$($r[0]).log`" 2>&1"
  Add-Content "$O\qmix_eval_runs.log" "$(Get-Date -Format s) end $($r[0]) exit=$LASTEXITCODE"
}
