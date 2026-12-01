# Internal: keeps the SSH tunnel up (started hidden by 40-tunnel.ps1). Records the ssh.exe pid so Stop is exact.
param([string]$SshKey, [string]$SshUser)
. "$PSScriptRoot\common.ps1"
$known = "$env:USERPROFILE\.ssh\known_hosts"
$a = @('-N', '-T', '-i', "`"$SshKey`"", '-o', 'ExitOnForwardFailure=yes', '-o', 'ServerAliveInterval=30', '-o', 'ServerAliveCountMax=3',
       '-o', 'StrictHostKeyChecking=yes', '-o', "UserKnownHostsFile=`"$known`"", '-o', 'BatchMode=yes',
       '-L', "127.0.0.1:$($P.vpsEngine):127.0.0.1:8080", '-L', "127.0.0.1:$($P.vpsBot):127.0.0.1:8130", "$SshUser@$Vps")
while ($true) {
  $s = Start-Process ssh.exe -ArgumentList $a -WindowStyle Hidden -PassThru -RedirectStandardError (Join-Path $LogDir 'tunnel.err.log')
  Save-Pid 'tunnel-ssh' $s.Id
  $s.WaitForExit()
  Add-Content (Join-Path $LogDir 'tunnel.log') "$(Get-Date -Format s) ssh exited $($s.ExitCode); retry in 10 s"
  Start-Sleep 10
}
