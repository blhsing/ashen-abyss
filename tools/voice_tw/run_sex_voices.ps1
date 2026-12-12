# VOICE agent 2026-11-28 (chargen 0.5): the other-sex hero voices, one after the other (gen.py all --voice <v>).
# Resumable: run it again and finished voices / lines are skipped. Stop: Stop-Process -Id <gen.py pid in RUNNING.txt> -Force, then this launcher.
$env:VT_THREADS = '8'
$py = "$env:LOCALAPPDATA\AshenAbyssTools\voice_tw\venvs\voxcpm\Scripts\python.exe"
$voices = if ($args.Count) { $args } else { @('hero_emberblade_f','hero_astromancer_m','hero_hunter_m','hero_soulbinder_f','hero_wildsoul_f','hero_forgebody_f','hero_lampknight_m','hero_pactbinder_f') }
foreach ($v in $voices) {
    "$(Get-Date -Format s) start $v"
    & powershell -NoProfile -ExecutionPolicy Bypass -File Y:\tools\voice_tw\x.ps1 $py Y:\tools\voice_tw\gen.py all --voice $v
    "$(Get-Date -Format s) end $v rc=$LASTEXITCODE"
}
