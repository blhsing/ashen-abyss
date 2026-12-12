param([string]$dir)
Add-Type -AssemblyName System.Drawing
foreach($c in 'emberblade','astromancer','hunter','soulbinder','wildsoul','forgebody','lampknight','pactbinder'){
 foreach($k in 'skin','hair'){
  $p="$dir\hero_${c}_base_${k}_c.jpg"; if(!(Test-Path $p)){ continue }
  $b=[System.Drawing.Bitmap]::FromFile($p); $sr=0;$sg=0;$sb=0;$n=0
  for($y=0;$y -lt $b.Height;$y+=16){ for($x=0;$x -lt $b.Width;$x+=16){ $q=$b.GetPixel($x,$y); $l=$q.R+$q.G+$q.B; if($l -gt 60 -and $l -lt 720){ $sr+=$q.R;$sg+=$q.G;$sb+=$q.B;$n++ } } }
  "{0} {1} {2:0} {3:0} {4:0} n={5} {6}x{7}" -f $c,$k,($sr/$n),($sg/$n),($sb/$n),$n,$b.Width,$b.Height
  $b.Dispose()
 }
}
