# Step 2b: Arcis Bot daemon on this PC (same Zig daemon as the VPS, Windows build), hearth %APPDATA%\Arcis\hearth.
# AI order: local llama-server :8096 first, VPS engine via tunnel :18080 second. Loopback 127.0.0.1:8130 only.
#   .\55-start-botd.ps1        .\55-start-botd.ps1 -Stop
param([switch]$Stop, [switch]$Routines)
. "$PSScriptRoot\common.ps1"
$exe = Join-Path $Bin 'arcis-botd.exe'
if ($Stop) { Stop-ByPid 'botd' 'arcis-botd.exe'; return }
$src = Join-Path $Kit 'bin\arcis-botd.exe'
$want = ((Get-Content (Join-Path $Kit 'bin\SHA256SUMS')) | Where-Object { $_ -match 'arcis-botd.exe' }) -split '\s+' | Select-Object -First 1
if ((Get-Sha256 $src) -ne $want) { throw "kit arcis-botd.exe sha256 mismatch" }
Copy-Item -Force $src $exe
if (-not (Test-Path $Hearth)) { New-Item -ItemType Directory -Force -Path $Hearth | Out-Null }
if (Test-Http "http://127.0.0.1:$($P.botd)/health") { Write-Host "botd already up"; return }
$env:ARCIS_HEARTH = $Hearth
$env:ARCIS_ENGINE = "http://127.0.0.1:$($P.chat)"
$env:ARCIS_ENGINE_FALLBACK = "http://127.0.0.1:$($P.vpsEngine)"
$env:ARCIS_MODEL = 'qwen3-4b-instruct'
# Track F (#30): "answered by" labels + load-aware failover (2 running on the PC model -> next one to the VPS).
# When neither answers, botd replies from its built-in library (hearth memory + paper desk) as "library".
$env:ARCIS_ENGINE_LABEL = 'pc'
$env:ARCIS_ENGINE_FALLBACK_LABEL = 'vps'
$env:ARCIS_ENGINE_MAX_INFLIGHT = '2'
$env:ARCIS_BOT_PORT = "$($P.botd)"
# The VPS stays the routine runner (desk digest every 2 h etc.). The PC copy serves chat/memory/inbox only,
# so the same routine never runs twice. Pass -Routines to let the PC run them too (decision, see README).
$env:ARCIS_ROUTINES = $(if ($Routines) { 'on' } else { 'off' })
$p = Start-Process -FilePath $exe -WindowStyle Hidden -PassThru -WorkingDirectory $Hearth `
      -RedirectStandardOutput (Join-Path $LogDir 'botd.out.log') -RedirectStandardError (Join-Path $LogDir 'botd.err.log')
Save-Pid 'botd' $p.Id
for ($i = 0; $i -lt 15; $i++) { if (Test-Http "http://127.0.0.1:$($P.botd)/health") { Write-Host "arcis-botd up on 127.0.0.1:$($P.botd) (pid $($p.Id))"; return }; Start-Sleep 1 }
throw "arcis-botd did not start; see $LogDir\botd.err.log"
