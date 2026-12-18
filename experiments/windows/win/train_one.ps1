# Windows equivalent of results/cap_train_one.sh (scenario main, physionet5c labels).
# Usage: powershell -File results\win\train_one.ps1 -Seed 1 -Out <abs out dir> [-TMax 300000]
param([int]$Seed, [string]$Out, [int]$TMax = 300000)
$ErrorActionPreference = "Continue"
$P = (Resolve-Path "$PSScriptRoot\..\..").Path
$env:PATH = "C:\Program Files\Microsoft\jdk-21.0.13.103-hotspot\bin;C:\Program Files\Git\cmd;$env:PATH"
$env:PYTHONPATH = "$P\src\EhealthFog\python"
$env:PYTHONWARNINGS = "ignore"
New-Item -ItemType Directory -Force $Out | Out-Null
Set-Location "$P\src\epymarl"
$py = "$P\.venv\Scripts\python.exe"
$a = @("src\main.py", "--config=mappo", "--env-config=ehealth_mobile_physionet5c", "with",
  "common_reward=True", "reward_scalarisation=mean", "use_cuda=False", "batch_size_run=3", "buffer_size=3", "batch_size=3",
  "env_args.mobScale=5", "env_args.load=1.4", "env_args.contention=1", "env_args.bgUtil=0.5", "env_args.migPriority=1",
  "env_args.liveMigration=1", "env_args.n_normal=2", "env_args.rw_alpha=2.0", "env_args.rw_beta=0.5", "env_args.rw_delta=0.0",
  "env_args.rw_lcap=5.0", "env_args.rw_eta=0.1", "env_args.rw_mix=0.5", "env_args.routineCapPerKmips=0.5", "env_args.rejectRtt=1",
  "lr=0.0001", "t_max=$TMax", "test_interval=20000", "test_nepisode=6", "save_model=True", "save_model_interval=25000",
  "seed=$Seed", "local_results_path=$Out", "common_reward=False")
"START $(Get-Date -Format s) seed=$Seed t_max=$TMax" | Out-File -Encoding utf8 "$Out\status.txt"
cmd /c "`"$py`" $($a -join ' ') > `"$Out\train.log`" 2>&1"
"END $(Get-Date -Format s) exit=$LASTEXITCODE" | Out-File -Encoding utf8 -Append "$Out\status.txt"
