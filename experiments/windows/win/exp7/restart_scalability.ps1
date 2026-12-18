# Relaunches scalability (2026-12-17): only the 5 requested policies; ma_efm_routine and fogR_local only with CAP; 900 s timeout.
$P = "C:\Users\LABORATORIO\Documents\Rommel\A_FutureInternet_MADRL_Movilidad"; $O = "$P\results\exp7"
$env:Path = "C:\Program Files\Microsoft\jdk-21.0.13.103-hotspot\bin;C:\Program Files\Git\cmd;" + $env:Path
$env:PYTHONPATH = "$P\src\EhealthFog\python"; $env:PYTHONWARNINGS = "ignore"
$env:JAVA_TOOL_OPTIONS = "-XX:+UseParallelGC -XX:ParallelGCThreads=2 -Xms1500m"
$proc = Start-Process "$P\.venv\Scripts\python.exe" -WindowStyle Hidden -PassThru -WorkingDirectory $P -ArgumentList "results\win\exp7\campaign_mobile_v3.py --out results\exp7\scalability.csv --resume --jobs 1 --scenarios main_p25 main_p100 --policies ma_efm_routine ma_edge_followme fogR_local ca_fogfollowme local --skip-nocap ma_efm_routine" -RedirectStandardOutput "$O\scalability.log" -RedirectStandardError "$O\scalability.err"
Add-Content "$P\results\win\exp7\run_exp7.log" "$(Get-Date -Format s) scalability restarted: 5 policies, routine only with CAP, timeout 900 s (pid $($proc.Id))"
