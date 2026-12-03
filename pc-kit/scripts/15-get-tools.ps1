# Step 1c (track F): small pinned tools from the kit manifest "tools" list (today: age, to decrypt VPS backups).
#   -Source auto (VPS mirror first, then the GitHub release URL) | mirror | public.  sha256-verified either way.
param([ValidateSet('auto','mirror','public')] [string]$Source = 'auto')
. "$PSScriptRoot\common.ps1"
$ToolDir = Join-Path $Local 'tools'
foreach ($t in $Manifest.tools) {
  $zip = Join-Path $ToolDir $t.file
  Get-Best "tools/$($t.file)" $t.url $zip $t.sha256 $t.size $Source
  $dest = Join-Path $ToolDir $t.id
  if (-not (Test-Path $dest)) { Expand-Archive -Force -Path $zip -DestinationPath $dest }
  $exe = Get-ChildItem -Path $dest -Recurse -Filter "$($t.id).exe" | Select-Object -First 1
  if ($exe) { Set-Content -Path (Join-Path $ToolDir "$($t.id).txt") -Value $exe.FullName; Write-Host "$($t.id) ready: $($exe.FullName)" }
}
