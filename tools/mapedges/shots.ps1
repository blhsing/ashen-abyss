# Runs the mapquest suite at the three UI sizes. Usage: shots.ps1 -Prefix before|after [-NoBuild]
param([string]$Prefix = 'after', [switch]$NoBuild)
foreach ($s in 0,1,2) {
  while ((tasklist | Select-String -SimpleMatch 'AshenAbyss') ) { Start-Sleep 30 }
  $a = "--win --mute --suite=mapquest --slot=90 --textscale=$s --shot=Y:\shots\mapquest\edges\${Prefix}_s$s.png --shot-at=900"
  if ($NoBuild -or $s -gt 0) { & Y:\tools\run.ps1 -GameArgs $a -Timeout 280 -Tag "mapedges_$Prefix$s" -Priority -NoBuild }
  else { & Y:\tools\run.ps1 -GameArgs $a -Timeout 280 -Tag "mapedges_$Prefix$s" -Priority }
  $bk = "$env:APPDATA\AshenAbyss\saves_test_backup"; New-Item -ItemType Directory -Force $bk | Out-Null
  Get-ChildItem "$env:APPDATA\AshenAbyss\saves" -Filter 'slot9*' -ErrorAction SilentlyContinue | Move-Item -Destination $bk -Force
  Get-ChildItem "$env:APPDATA\AshenAbyss\saves" -Filter 'slot0*' -ErrorAction SilentlyContinue | Move-Item -Destination $bk -Force
}
