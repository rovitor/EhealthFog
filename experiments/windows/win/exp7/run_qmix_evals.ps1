# Five QMIX evaluations in parallel (main, seeds 2001-2010), then merge into results\exp7\qmix_eval.csv.
# Launch it detached (Win32_Process Create), never as a child of an interactive session.
$P = "C:\Users\LABORATORIO\Documents\Rommel\A_FutureInternet_MADRL_Movilidad"; $O = "$P\results\exp7"
Set-Location $P
$env:Path = "C:\Program Files\Microsoft\jdk-21.0.13.103-hotspot\bin;C:\Program Files\Git\cmd;" + $env:Path
$env:PYTHONPATH = "$P\src\EhealthFog\python"; $env:PYTHONWARNINGS = "ignore"
$env:JAVA_TOOL_OPTIONS = "-XX:+UseParallelGC -XX:ParallelGCThreads=2 -Xms1500m"
Add-Type -Namespace W7E -Name P -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[W7E.P]::SetThreadExecutionState([uint32]"0x80000001") | Out-Null   # keep awake until this script ends
$log = "$O\qmix_eval_runs.log"; $py = "$P\.venv\Scripts\python.exe"
$jobs = @(@(1, "final", "200200"), @(2, "final", "200200"), @(3, "final", "200200"), @(2, "75200", "75200"), @(2, "100200", "100200"))
$procs = @()
foreach ($j in $jobs) {
  $tag = "s$($j[0])_$($j[1])"
  $q = Start-Process $py -WindowStyle Hidden -PassThru -WorkingDirectory $P -ArgumentList "results\win\exp7\qmix_eval.py $tag results\exp7\pilot_qmix_main_s$($j[0]) $($j[2])" -RedirectStandardOutput "$O\qmix_eval_$tag.log" -RedirectStandardError "$O\qmix_eval_$tag.err"
  $null = $q.Handle; $procs += ,@($tag, $q)
  Add-Content $log "$(Get-Date -Format s) start $tag pid=$($q.Id)"
}
foreach ($x in $procs) { $x[1].WaitForExit(); Add-Content $log "$(Get-Date -Format s) end $($x[0]) exit=$($x[1].ExitCode)" }
& $py -c "import pandas as pd; pd.concat([pd.read_csv(f'results/exp7/qmix_eval_{t}.csv') for t in ['s1_final','s2_final','s3_final','s2_75200','s2_100200']]).to_csv('results/exp7/qmix_eval.csv', index=False, lineterminator='\n')"
Add-Content $log "$(Get-Date -Format s) ALL DONE merge exit=$LASTEXITCODE"
