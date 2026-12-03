# Track B (#11): two-way hearth sync with the VPS (VPS primary). Run any time; safe to repeat.
#   1. stops the PC arcis-botd for the copy, packs + encrypts %APPDATA%\Arcis\hearth (same format as the kit import)
#   2. uploads it to the VPS write-only drop folder (/inbox, restricted sftp; needs add-pc-access.sh --with-sync)
#   3. the VPS merges it (3-way: facts added on either side kept, deletions on either side honoured, same-id
#      conflicts -> VPS wins, diverged chats -> VPS copy + .pc-conflict copy, member chats never leave the VPS)
#   4. downloads the merged hearth, verifies sha256, swaps it in (old copy kept as hearth.pre-sync-<time>), restarts botd
#   .\56-sync-hearth.ps1            .\56-sync-hearth.ps1 -DryRun   (pack + upload nothing; just show what would be sent)
param([string]$PassFile = "$env:LOCALAPPDATA\Arcis\run\hearth.pass", [string]$SshKey = "$env:USERPROFILE\.ssh\arcis_pc_ed25519",
      [string]$SshUser = 'arcispc', [int]$WaitSec = 240, [switch]$DryRun)
. "$PSScriptRoot\common.ps1"
if (-not (Test-Path $PassFile)) { throw "missing $PassFile (keep a copy of hearth.pass there for sync; it is never printed)" }
if (-not (Test-Path $Hearth)) { throw "no hearth at $Hearth; run 50-import-hearth.ps1 first" }
$openssl = (Get-Command openssl.exe -ErrorAction SilentlyContinue).Source
if (-not $openssl) { foreach ($c in @("$env:ProgramFiles\Git\usr\bin\openssl.exe", "$env:ProgramFiles\Git\mingw64\bin\openssl.exe")) { if (Test-Path $c) { $openssl = $c } } }
if (-not $openssl) { throw "openssl.exe not found (install Git for Windows)" }
$ts = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ')
$work = Join-Path $Local "sync-$ts"; New-Item -ItemType Directory -Force -Path $work | Out-Null
$name = "pc-hearth-$ts.arcis-hearth"; $bundle = Join-Path $work $name; $tgz = Join-Path $work 'pc.tgz'
$wasUp = Test-Http "http://127.0.0.1:$($P.botd)/health"
if ($wasUp -and -not $DryRun) { & "$PSScriptRoot\55-start-botd.ps1" -Stop }
# botd stays stopped until the merged hearth is in place (about 30 s), so no PC chat can be lost in between
try {
& tar.exe -czf $tgz -C $Hearth --exclude=confirm .
if ($LASTEXITCODE -ne 0) { throw "pack failed" }
& $openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt -pass "file:$PassFile" -in $tgz -out $bundle
if ($LASTEXITCODE -ne 0) { throw "encrypt failed" }
Remove-Item -Force $tgz
if ($DryRun) { Write-Host "dry run: would upload $name ($((Get-Item $bundle).Length) bytes)"; Remove-Item -Recurse -Force $work; return }
"put `"$bundle`" /inbox/$name" | & sftp.exe -i $SshKey -b - "$SshUser@$Vps"
if ($LASTEXITCODE -ne 0) { throw "upload failed (is add-pc-access.sh --with-sync applied on the VPS?)" }
Write-Host "uploaded $name; waiting for the VPS merge (up to $WaitSec s)"
$st = $null; $deadline = (Get-Date).AddSeconds($WaitSec)
while ((Get-Date) -lt $deadline) {
  Start-Sleep -Seconds 5
  Remove-Item -Force (Join-Path $work 'hearth-sync-latest.json') -ErrorAction SilentlyContinue
  "lcd `"$work`"`nget /outbox/hearth-sync-latest.json" | & sftp.exe -q -i $SshKey -b - "$SshUser@$Vps" 2>$null | Out-Null
  $f = Join-Path $work 'hearth-sync-latest.json'
  if (Test-Path $f) { $st = Get-Content $f -Raw | ConvertFrom-Json; if ($st.pc_bundle -eq $name) { break } else { $st = $null } }
}
if (-not $st) { throw "the VPS did not publish a merge for $name in time; nothing on the PC was changed" }
"lcd `"$work`"`nget /outbox/$($st.bundle)" | & sftp.exe -i $SshKey -b - "$SshUser@$Vps"
$merged = Join-Path $work $st.bundle
if ((Get-Sha256 $merged) -ne $st.sha256) { throw "merged bundle sha256 mismatch; nothing on the PC was changed" }
$new = Join-Path $Data "hearth.sync-$ts"; New-Item -ItemType Directory -Force -Path $new | Out-Null
& $openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass "file:$PassFile" -in $merged -out $tgz
if ($LASTEXITCODE -ne 0) { throw "decrypt failed" }
& tar.exe -xzf $tgz -C $new; if ($LASTEXITCODE -ne 0) { throw "unpack failed" }
Remove-Item -Force $tgz
$old = Join-Path $Data "hearth.pre-sync-$ts"
Move-Item $Hearth $old; Move-Item $new $Hearth
} finally { if ($wasUp -and -not $DryRun) { & "$PSScriptRoot\55-start-botd.ps1" } }
Get-ChildItem $Data -Directory -Filter 'hearth.pre-sync-*' | Sort-Object Name | Select-Object -SkipLast 3 | Remove-Item -Recurse -Force
Remove-Item -Recurse -Force $work
$r = $st.report
Write-Host ("synced: +{0} facts from PC, {1} deleted by PC, {2} deleted on VPS, {3} same-id conflicts (VPS kept), {4} chats from PC, {5} diverged chats (PC copy kept as .pc-conflict)" -f `
  $r.facts_added_from_pc, $r.facts_deleted_by_pc, $r.facts_deleted_on_vps, @($r.fact_conflicts).Count, @($r.sessions_from_pc).Count, @($r.sessions_conflict).Count)
Write-Host "previous PC hearth kept at $old (newest 3 kept)"
