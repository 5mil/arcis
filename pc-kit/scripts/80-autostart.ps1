# Step 5 (optional): start everything at logon via per-user Scheduled Tasks (no admin, no services, no firewall rules).
#   .\80-autostart.ps1            register     .\80-autostart.ps1 -Remove    unregister
param([switch]$Remove, [switch]$Plus)
. "$PSScriptRoot\common.ps1"
$names = @('Arcis-LLM', 'Arcis-Tunnel', 'Arcis-Botd')
if ($Remove) { foreach ($n in $names) { Unregister-ScheduledTask -TaskName $n -Confirm:$false -ErrorAction SilentlyContinue; Write-Host "removed $n" }; return }
$ps = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
$plusArg = $(if ($Plus) { ' -Plus' } else { '' })
$map = @{ 'Arcis-LLM' = "30-start-llm.ps1$plusArg"; 'Arcis-Tunnel' = '40-tunnel.ps1'; 'Arcis-Botd' = '55-start-botd.ps1' }
$delay = 0
foreach ($n in $names) {
  $a = New-ScheduledTaskAction -Execute $ps -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PSScriptRoot\$($map[$n])`""
  $t = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME; $t.Delay = "PT$($delay)S"; $delay += 30
  Register-ScheduledTask -TaskName $n -Action $a -Trigger $t -Settings (New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -ExecutionTimeLimit 0) -Force | Out-Null
  Write-Host "registered $n"
}
Write-Host "arcis.exe itself is not auto-started; launch it with .\60-arcis.ps1 (or add your own shortcut)."
