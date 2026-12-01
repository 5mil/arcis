# Rollback. Stops only the exact PIDs this kit started. Removes files only with the matching switch.
#   .\90-rollback.ps1                   stop everything + remove autostart tasks (files kept)
#   -RemoveModels -RemoveLlama -RemoveBin -RemoveLocal1   delete downloaded files
#   -RestoreHearth   move %APPDATA%\Arcis\hearth to hearth.rollback-<time> (never deleted)
param([switch]$RemoveModels, [switch]$RemoveLlama, [switch]$RemoveBin, [switch]$RestoreHearth)
. "$PSScriptRoot\common.ps1"
& "$PSScriptRoot\80-autostart.ps1" -Remove
Stop-ByPid 'arcis' 'arcis*.exe'
Stop-ByPid 'botd' 'arcis-botd.exe'
& "$PSScriptRoot\40-tunnel.ps1" -Stop
& "$PSScriptRoot\30-start-llm.ps1" -Stop
if ($RestoreHearth -and (Test-Path $Hearth)) { $d = "$Hearth.rollback-$(Get-Date -Format yyyyMMdd-HHmmss)"; Move-Item $Hearth $d; Write-Host "hearth moved to $d" }
if ($RemoveModels) { Get-ChildItem (Join-Path $Local 'llm') -Filter '*.gguf' -ErrorAction SilentlyContinue | Remove-Item -Force; Write-Host "removed kit models in $Local\llm" }
if ($RemoveLlama)  { Remove-Item -Recurse -Force (Join-Path $Local 'llama') -ErrorAction SilentlyContinue; Write-Host "removed llama.cpp" }
if ($RemoveBin)    { Remove-Item -Recurse -Force $Bin -ErrorAction SilentlyContinue; Write-Host "removed kit binaries" }
Write-Host "Your original arcis.exe v0.7.0 and %APPDATA%\Arcis (except hearth when -RestoreHearth) are untouched."
