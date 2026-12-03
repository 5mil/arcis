# Step 2: bring the VPS hearth to this PC. Encrypted file + passphrase come from the VPS outbox (sftp, restricted key).
# Imports into %APPDATA%\Arcis\hearth only if that folder is empty or missing; never overwrites.
#   .\50-import-hearth.ps1                         fetch newest hearth-*.arcis-hearth + hearth.pass, verify, decrypt, unpack
#   .\50-import-hearth.ps1 -File C:\path\x.arcis-hearth -PassFile C:\path\hearth.pass    (already copied by hand)
param([string]$File = '', [string]$PassFile = '', [string]$SshKey = "$env:USERPROFILE\.ssh\arcis_pc_ed25519", [string]$SshUser = 'arcispc')
. "$PSScriptRoot\common.ps1"
$in = Join-Path $Local 'inbox'; New-Item -ItemType Directory -Force -Path $in | Out-Null
if (-not $File) {
  "lcd `"$in`"`nget SHA256SUMS`nget hearth-*.arcis-hearth`nget hearth.pass" | & sftp.exe -i $SshKey -b - "$SshUser@$Vps"
  if ($LASTEXITCODE -ne 0) { throw "sftp fetch failed" }
  $File = (Get-ChildItem $in -Filter 'hearth-*.arcis-hearth' | Sort-Object Name | Select-Object -Last 1).FullName
  $PassFile = Join-Path $in 'hearth.pass'
  $want = (Get-Content (Join-Path $in 'SHA256SUMS') | Where-Object { $_ -match [regex]::Escape((Split-Path -Leaf $File)) }) -split '\s+' | Select-Object -First 1
  if ((Get-Sha256 $File) -ne $want) { throw "hearth file sha256 does not match SHA256SUMS" }
  Write-Host "hearth file verified: $File"
}
# lock the passphrase file to this user (it is never printed)
& icacls.exe $PassFile /inheritance:r /grant:r "$($env:USERNAME):(R,W)" | Out-Null
if ((Test-Path $Hearth) -and (Get-ChildItem $Hearth -Force | Select-Object -First 1)) { throw "$Hearth is not empty; refusing to overwrite (see README rollback to swap)" }
$openssl = (Get-Command openssl.exe -ErrorAction SilentlyContinue).Source
if (-not $openssl) { foreach ($c in @("$env:ProgramFiles\Git\usr\bin\openssl.exe", "$env:ProgramFiles\Git\mingw64\bin\openssl.exe")) { if (Test-Path $c) { $openssl = $c } } }
if (-not $openssl) { throw "openssl.exe not found (install Git for Windows)" }
$tgz = Join-Path $in 'hearth.tgz'
& $openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass "file:$PassFile" -in $File -out $tgz
if ($LASTEXITCODE -ne 0) { Remove-Item -Force $tgz -ErrorAction SilentlyContinue; throw "decrypt failed (wrong passphrase or damaged file)" }
New-Item -ItemType Directory -Force -Path $Hearth | Out-Null
& tar.exe -xzf $tgz -C $Hearth
if ($LASTEXITCODE -ne 0) { throw "unpack failed" }
Remove-Item -Force $tgz
foreach ($f in @('memory.json', 'routines.json')) { if (-not (Test-Path (Join-Path $Hearth $f))) { Write-Host "note: $f not in export (fine if empty)" } }
Write-Host "hearth imported to $Hearth"
Write-Host "Delete the passphrase copy when done:  Remove-Item `"$PassFile`""
