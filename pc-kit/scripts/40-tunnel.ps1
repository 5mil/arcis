# Step 3: SSH tunnel PC -> VPS. Loopback on both ends; opens NO new public port on the VPS (only SSH :22).
#   127.0.0.1:18080 -> VPS 127.0.0.1:8080 (Arcis engine /v1)     127.0.0.1:18130 -> VPS 127.0.0.1:8130 (arcis-botd)
# Uses the restricted 'arcispc' account (forwarding to those two ports + sftp outbox only; no shell).
#   .\40-tunnel.ps1          start (background, auto-reconnect loop in a hidden PowerShell)
#   .\40-tunnel.ps1 -Stop    stop exactly the pids this script started
param([switch]$Stop, [string]$SshKey = "$env:USERPROFILE\.ssh\arcis_pc_ed25519", [string]$SshUser = 'arcispc')
. "$PSScriptRoot\common.ps1"
if ($Stop) { Stop-ByPid 'tunnel-loop' 'powershell.exe'; Stop-ByPid 'tunnel-ssh' 'ssh.exe'; return }
if (Test-Http "http://127.0.0.1:$($P.vpsEngine)/health") { Write-Host "tunnel already up"; return }
$p = Start-Process powershell.exe -WindowStyle Hidden -PassThru -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSScriptRoot\41-tunnel-loop.ps1`"", '-SshKey', "`"$SshKey`"", '-SshUser', $SshUser)
Save-Pid 'tunnel-loop' $p.Id
for ($i = 0; $i -lt 20; $i++) { if (Test-Http "http://127.0.0.1:$($P.vpsEngine)/health") { Write-Host "tunnel up (loop pid $($p.Id)); VPS engine at http://127.0.0.1:$($P.vpsEngine)"; return }; Start-Sleep 1 }
Write-Host "tunnel not up yet; check $LogDir\tunnel.err.log (first time: run once interactively to accept the host key, see README)"
