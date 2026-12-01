# Step 0: read-only checks. Changes nothing.
. "$PSScriptRoot\common.ps1"
$ok = $true
function Check([string]$what, [bool]$pass, [string]$hint) {
  if ($pass) { Write-Host "[ok]   $what" } else { Write-Host "[MISS] $what  -> $hint"; $script:ok = $false }
}
$os = Get-CimInstance Win32_OperatingSystem
$ramGB = [math]::Round($os.TotalVisibleMemorySize / 1MB, 1)
$freeGB = [math]::Round($os.FreePhysicalMemory / 1MB, 1)
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$drive = Get-PSDrive -Name ($env:LOCALAPPDATA.Substring(0,1))
$diskGB = [math]::Round($drive.Free / 1GB, 1)
Write-Host "Windows $($os.Caption) build $($os.BuildNumber)"
Write-Host "CPU: $($cpu.Name)  cores=$($cpu.NumberOfCores) threads=$($cpu.NumberOfLogicalProcessors)"
Write-Host "RAM: $ramGB GB total, $freeGB GB free now"
Write-Host "Disk free on $($drive.Name): $diskGB GB"
Get-CimInstance Win32_VideoController | ForEach-Object {
  $vram = if ($_.AdapterRAM) { [math]::Round($_.AdapterRAM / 1GB, 1) } else { '?' }
  Write-Host "GPU: $($_.Name)  (reported VRAM ~$vram GB; Windows caps this field at 4 GB, so treat as a floor)"
}
Check "64-bit Windows 10 1803+ / 11" ([int]$os.BuildNumber -ge 17134) "upgrade Windows"
Check "RAM >= 16 GB (32 GB planned)" ($ramGB -ge 15.5) "core set needs ~8 GB free; plus set ~20 GB free"
Check "disk >= 25 GB free (core+plus ~16 GB)" ($diskGB -ge 25) "free space or skip the plus set"
Check "curl.exe (built in)" ([bool](Get-Command curl.exe -ErrorAction SilentlyContinue)) "Windows 10 1803+ ships it"
Check "tar.exe (built in)" ([bool](Get-Command tar.exe -ErrorAction SilentlyContinue)) "Windows 10 1803+ ships it"
Check "OpenSSH client ssh.exe / sftp.exe" ([bool](Get-Command ssh.exe -ErrorAction SilentlyContinue)) "Settings > Apps > Optional features > OpenSSH Client"
$openssl = Get-Command openssl.exe -ErrorAction SilentlyContinue
if (-not $openssl) { foreach ($c in @("$env:ProgramFiles\Git\usr\bin\openssl.exe", "$env:ProgramFiles\Git\mingw64\bin\openssl.exe")) { if (Test-Path $c) { $openssl = $c } } }
Check "openssl.exe (Git for Windows has one) for hearth decrypt" ([bool]$openssl) "install Git for Windows https://git-scm.com/download/win"
Check "SSH key for the PC tunnel (~\.ssh\arcis_pc_ed25519)" (Test-Path "$env:USERPROFILE\.ssh\arcis_pc_ed25519") "ssh-keygen -t ed25519 -f `$env:USERPROFILE\.ssh\arcis_pc_ed25519 -C arcis-pc   (then send ONLY the .pub file contents)"
foreach ($k in $P.Keys) { Check "port 127.0.0.1:$($P[$k]) free ($k)" (Test-PortFree $P[$k]) "something already listens there; stop it or edit `$P in common.ps1" }
Check "arcis.exe v0.7.0 present (to keep as the rollback copy)" ((Test-Path "$env:USERPROFILE\Desktop\arcis.exe") -or (Get-Command arcis.exe -ErrorAction SilentlyContinue)) "note where your current arcis.exe lives; edit the path in 60-arcis.ps1 if not on the Desktop"
if ($ok) { Write-Host "`nAll prerequisites look good." } else { Write-Host "`nFix the [MISS] lines above, then re-run." }
