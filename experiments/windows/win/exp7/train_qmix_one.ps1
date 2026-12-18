# QMIX on the main scenario (exp7 item 3). Usage: train_qmix_one.ps1 -Seed 1 -Out <abs dir> [-TMax 200000]
param([int]$Seed, [string]$Out, [int]$TMax = 200000)
$ErrorActionPreference = "Continue"
$P = (Resolve-Path "$PSScriptRoot\..\..\..").Path
$env:PATH = "C:\Program Files\Microsoft\jdk-21.0.13.103-hotspot\bin;C:\Program Files\Git\cmd;$env:PATH"
$env:PYTHONPATH = "$P\src\EhealthFog\python"
$env:PYTHONWARNINGS = "ignore"
New-Item -ItemType Directory -Force $Out | Out-Null
Set-Location "$P\src\epymarl"
$py = "$P\.venv\Scripts\python.exe"
$a = @("src\main.py", "--config=qmix", "--env-config=ehealth_mobile", "with",
  "common_reward=True", "reward_scalarisation=mean", "use_cuda=False", "buffer_size=500", "batch_size=16", "batch_size_run=1",
  "lr=0.0005", "epsilon_anneal_time=50000", "hidden_dim=64",
  "env_args.mobScale=5", "env_args.load=1.4", "env_args.contention=1", "env_args.bgUtil=0.5", "env_args.migPriority=1",
  "env_args.liveMigration=1", "env_args.n_targets=3", "env_args.n_normal=1", "env_args.rw_alpha=2.0", "env_args.rw_beta=0.5",
  "env_args.rw_delta=0.0", "env_args.rw_lcap=5.0", "env_args.rw_eta=0.01",
  "t_max=$TMax", "test_interval=20000", "test_nepisode=6", "save_model=True", "save_model_interval=25000",
  "seed=$Seed", "local_results_path=$Out")
"START $(Get-Date -Format s) seed=$Seed t_max=$TMax" | Out-File -Encoding utf8 "$Out\status.txt"
cmd /c "`"$py`" $($a -join ' ') > `"$Out\train.log`" 2>&1"
"END $(Get-Date -Format s) exit=$LASTEXITCODE" | Out-File -Encoding utf8 -Append "$Out\status.txt"
