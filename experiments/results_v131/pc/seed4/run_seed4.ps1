# Launches eval_seed4.py detached (no power settings touched). Log: results\win\review\seed4\eval.log / eval.err
$P = (Resolve-Path "$PSScriptRoot\..\..\..\..").Path
$env:PATH = "C:\Program Files\Microsoft\jdk-21.0.13.103-hotspot\bin;C:\Program Files\Git\cmd;$env:PATH"
$env:PYTHONPATH = "$P\src\EhealthFog\python"; $env:PYTHONWARNINGS = "ignore"; $env:PYTHONDONTWRITEBYTECODE = "1"
$env:JAVA_TOOL_OPTIONS = "-XX:+UseParallelGC -XX:ParallelGCThreads=2 -Xms1500m"
$p = Start-Process "$P\.venv\Scripts\python.exe" -WindowStyle Hidden -PassThru -WorkingDirectory $P `
    -ArgumentList "results\win\review\seed4\eval_seed4.py --jobs 5" `
    -RedirectStandardOutput "$PSScriptRoot\eval.log" -RedirectStandardError "$PSScriptRoot\eval.err"
"$($p.Id)" | Out-File -Encoding ascii "$PSScriptRoot\eval.pid"
