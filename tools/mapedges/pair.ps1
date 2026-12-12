# pair.ps1 -A before.png -B after.png -Out cmp.png -X -Y -W -H -Scale : crops the same box of both and puts them side by side
param([string]$A, [string]$B, [string]$Out, [int]$X, [int]$Y, [int]$W, [int]$H, [int]$Scale = 2)
Add-Type -AssemblyName System.Drawing
$bmp = New-Object System.Drawing.Bitmap ($W * $Scale * 2 + 8), ($H * $Scale)
$g = [System.Drawing.Graphics]::FromImage($bmp); $g.Clear([System.Drawing.Color]::FromArgb(60, 50, 40))
$g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::NearestNeighbor
$g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::Half
$i = 0
foreach ($f in $A, $B) {
  $src = [System.Drawing.Image]::FromFile($f)
  $g.DrawImage($src, (New-Object System.Drawing.Rectangle ($i * ($W * $Scale + 8)), 0, ($W * $Scale), ($H * $Scale)), (New-Object System.Drawing.Rectangle $X, $Y, $W, $H), [System.Drawing.GraphicsUnit]::Pixel)
  $src.Dispose(); $i++
}
$bmp.Save($Out, [System.Drawing.Imaging.ImageFormat]::Png); $g.Dispose(); $bmp.Dispose()
