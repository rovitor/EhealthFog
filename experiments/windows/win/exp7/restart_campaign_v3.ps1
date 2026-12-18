# Relaunches campaign v3 alone (2026-12-17 decision: fogR only with CAP, 900 s episode timeout, status column).
# Keep-awake stays with run_exp7.ps1, which is still running QMIX.
$P = "C:\Users\LABORATORIO\Documents\Rommel\A_FutureInternet_MADRL_Movilidad"; $O = "$P\results\exp7"
$env:Path = "C:\Program Files\Microsoft\jdk-21.0.13.103-hotspot\bin;C:\Program Files\Git\cmd;" + $env:Path
$env:PYTHONPATH = "$P\src\EhealthFog\python"; $env:PYTHONWARNINGS = "ignore"
$env:JAVA_TOOL_OPTIONS = "-XX:+UseParallelGC -XX:ParallelGCThreads=2 -Xms1500m"
$proc = Start-Process "$P\.venv\Scripts\python.exe" -WindowStyle Hidden -PassThru -WorkingDirectory $P -ArgumentList "results\win\exp7\campaign_mobile_v3.py --out results\exp7\campaign_v3.csv --resume --jobs 4 --scenarios main bg0 bg0.8 dev2700 fastmob weakedge physionet5c" -RedirectStandardOutput "$O\campaign_v3.log" -RedirectStandardError "$O\campaign_v3.err"
Add-Content "$P\results\win\exp7\run_exp7.log" "$(Get-Date -Format s) campaign_v3 restarted with timeout 900 s / fogR cap-only (pid $($proc.Id))"
