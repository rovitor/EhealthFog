# Smoke test of campaign_review.py: 1 seed, 3 s of simulated time, a few policies; prints the CSV columns.
$P = (Resolve-Path "$PSScriptRoot\..\..\..").Path
$env:PATH = "C:\Program Files\Microsoft\jdk-21.0.13.103-hotspot\bin;$env:PATH"
$env:PYTHONPATH = "$P\src\EhealthFog\python"; $env:PYTHONWARNINGS = "ignore"
Set-Location $P
New-Item -ItemType Directory -Force "$P\results\review\smoke" | Out-Null
& "$P\.venv\Scripts\python.exe" results\win\review\campaign_review.py --out results\review\smoke\smoke.csv --jobs 2 `
    --scenarios main main_mob1 --seeds 3001 --simTime 3000 --policies local ma_efm_routine efmR_d03 host_followme_R `
    --skip-nocap ma_efm_routine --keep-windows results\review\smoke\windows
& "$P\.venv\Scripts\python.exe" -c "import pandas as pd; d=pd.read_csv(r'results\review\smoke\smoke.csv'); print(d.columns.tolist()); print(d[['scenario','policy','status','return','crit_gen','crit_done','crit_unfinished','norm_unfinished','miss_10ms','miss_50ms','critical_p999_ms','wall_s']].to_string())"
