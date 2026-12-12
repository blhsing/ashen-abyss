param($p)
$b=[IO.File]::ReadAllBytes($p); $l=[BitConverter]::ToUInt32($b,12)
$j=[Text.Encoding]::UTF8.GetString($b,20,$l) | ConvertFrom-Json
foreach($m in $j.meshes){ foreach($pr in $m.primitives){ $a=$j.accessors[$pr.attributes.POSITION]; "{0} n={1} min={2} max={3} targets={4}" -f $m.name,$a.count,($a.min -join ','),($a.max -join ','),($pr.targets.Count) } }
($j.skins[0].joints | % { $j.nodes[$_].name }) -join ' '
