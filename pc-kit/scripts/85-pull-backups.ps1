# Step 8b (track F #32): pull the VPS nightly encrypted backups to this PC (offsite copy). Read-only sftp as arcispc.
#   .\85-pull-backups.ps1                 pull LATEST (and any missing) bundles, verify sha256, keep newest -Keep
#   .\85-pull-backups.ps1 -TestDecrypt    also decrypt the newest one to a temp dir and check its inner manifest
#   .\85-pull-backups.ps1 -Register       add a daily 09:15 Scheduled Task for this user (no admin needed)
#   .\85-pull-backups.ps1 -Unregister     remove that task
# Bundles: *.tar.zst.age (encrypted to this PC's ssh key; decrypt with age -i ~\.ssh\arcis_pc_ed25519)
#          *.tar.zst.enc (older/passfile mode: openssl aes-256-cbc pbkdf2 200k; the passphrase stays on the VPS
#                         in /etc/arcis-ops/backup.pass until an admin copies it to %APPDATA%\Arcis\backup.pass)
param([int]$Keep = 14, [switch]$TestDecrypt, [switch]$Register, [switch]$Unregister)
. "$PSScriptRoot\common.ps1"
$Dest = Join-Path $Local 'backups'; New-Item -ItemType Directory -Force -Path $Dest | Out-Null
$TaskName = 'Arcis VPS backup pull'
if ($Unregister) { Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue; Write-Host "removed task"; return }
if ($Register) {
  $a = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`""
  $t = New-ScheduledTaskTrigger -Daily -At 9:15am
  Register-ScheduledTask -TaskName $TaskName -Action $a -Trigger $t -Description 'Pull Arcis VPS encrypted backups (read-only sftp)' -Force | Out-Null
  Write-Host "registered daily task '$TaskName' (09:15 local)"; return
}
if (-not (Test-Mirror)) { throw "VPS outbox not reachable as $MirrorUser (key $MirrorKey). Run vps/add-pc-access.sh first." }
$listing = "ls -1 backups" | & sftp.exe -q -o BatchMode=yes -i $MirrorKey -b - "$MirrorUser@$Vps"
$names = $listing | ForEach-Object { ($_ -split '/')[-1].Trim() } | Where-Object { $_ -match '^arcis-backup-\d{8}T\d{6}Z\.tar\.zst\.(age|enc)$' } | Sort-Object -Descending
if (-not $names) { Write-Host "no bundles on the VPS yet"; return }
$got = 0
foreach ($n in ($names | Select-Object -First $Keep)) {
  $f = Join-Path $Dest $n
  if (Test-Path $f) { continue }
  "get `"backups/$n`" `"$f.part`"`nget `"backups/$n.sha256`" `"$f.sha256`"" | & sftp.exe -q -o BatchMode=yes -i $MirrorKey -b - "$MirrorUser@$Vps"
  if ($LASTEXITCODE -ne 0) { Write-Warning "pull failed: $n"; continue }
  $want = ((Get-Content "$f.sha256" -Raw) -split '\s+')[0].ToLower()
  if ((Get-Sha256 "$f.part") -ne $want) { Move-Item -Force "$f.part" "$f.BADSHA"; Write-Warning "SHA256 MISMATCH $n"; continue }
  Move-Item -Force "$f.part" $f; $got++; Write-Host "ok $n"
}
# retention: newest $Keep bundles locally
Get-ChildItem $Dest -Filter 'arcis-backup-*.tar.zst.*' | Where-Object { $_.Name -notmatch '\.sha256$|\.part$|\.BADSHA$' } |
  Sort-Object Name -Descending | Select-Object -Skip $Keep | ForEach-Object { Remove-Item -Force $_.FullName, "$($_.FullName).sha256" -ErrorAction SilentlyContinue; Write-Host "pruned $($_.Name)" }
Write-Host "pulled $got new bundle(s) into $Dest"
if ($TestDecrypt) {
  $newest = Get-ChildItem $Dest -Filter 'arcis-backup-*.tar.zst.*' | Where-Object { $_.Name -match '\.(age|enc)$' } | Sort-Object Name -Descending | Select-Object -First 1
  $tmp = Join-Path $env:TEMP ("arcis-restore-test-" + [guid]::NewGuid().ToString('N').Substring(0,8)); New-Item -ItemType Directory $tmp | Out-Null
  $zst = Join-Path $tmp 'b.tar.zst'
  if ($newest.Name -like '*.age') {
    $age = Get-Content (Join-Path $Local 'tools\age.txt') -ErrorAction SilentlyContinue
    if (-not $age) { throw "age.exe missing: run .\15-get-tools.ps1" }
    & $age -d -i $MirrorKey -o $zst $newest.FullName
  } else {
    $pass = Join-Path $Data 'backup.pass'; if (-not (Test-Path $pass)) { throw "passfile-mode bundle: copy the VPS /etc/arcis-ops/backup.pass to $pass first" }
    & openssl.exe enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass "file:$pass" -in $newest.FullName -out $zst
  }
  if ($LASTEXITCODE -ne 0) { throw "decrypt failed" }
  & tar.exe --zstd -xf $zst -C $tmp 2>$null
  if ($LASTEXITCODE -ne 0) { throw "tar.exe could not unpack zstd (Windows 11 tar supports --zstd; else use 7-Zip)" }
  $bad = 0
  foreach ($line in Get-Content (Join-Path $tmp 'MANIFEST.sha256')) {
    $sha, $rel = $line -split '\s+', 2; $rel = $rel.TrimStart('*').TrimStart('.', '/')
    if ($rel -eq 'MANIFEST.sha256') { continue }
    if ((Get-Sha256 (Join-Path $tmp $rel)) -ne $sha) { $bad++; Write-Warning "bad: $rel" }
  }
  Remove-Item -Recurse -Force $tmp
  if ($bad) { throw "restore test FAILED ($bad files)" } else { Write-Host "restore test OK: $($newest.Name)" }
}
