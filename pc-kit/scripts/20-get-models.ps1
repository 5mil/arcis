# Step 1b: model weights, sha256-verified. Sets: core (required), plus, max, house, photo.
#   .\20-get-models.ps1 -Sets core,plus,house
#   -Source auto (default: VPS mirror arcispc@VPS:mirror/models when reachable, else Hugging Face; sha256 either way)
#   -Source hf   (Hugging Face CDN only)   -Source vps  (sftp from the VPS outbox models/; only files the VPS holds)
#   -Source mirror (VPS mirror only)
param([string[]]$Sets = @('core'), [ValidateSet('auto','hf','vps','mirror')] [string]$Source = 'auto',
      [string]$SshKey = "$env:USERPROFILE\.ssh\arcis_pc_ed25519", [string]$SshUser = 'arcispc')
. "$PSScriptRoot\common.ps1"
$want = $Manifest.models | Where-Object { $Sets -contains $_.set }
if (-not $want) { throw "no models in sets: $($Sets -join ',')" }
$totalGB = [math]::Round((($want | Measure-Object -Property size -Sum).Sum) / 1GB, 1)
Write-Host "Will fetch $($want.Count) files, $totalGB GB total, from $Source"
foreach ($m in $want) {
  $dest = if ($m.dest -eq 'house') { Join-Path (Join-Path $Data 'models') ($m.file -replace '/', '\') } else { Join-Path $LlmDir $m.file }
  if ($Source -eq 'vps' -and $m.vps) {
    if (Test-Sha256 $dest $m.sha256) { Write-Host "ok (already verified) $dest"; continue }
    # The VPS outbox exposes read-only copies under models/ (see vps/add-pc-access.sh -WithModels)
    "get models/$($m.file) `"$dest.part`"" | & sftp.exe -i $SshKey -b - "$SshUser@$Vps"
    if ($LASTEXITCODE -ne 0) { throw "sftp failed for $($m.file)" }
    $got = Get-Sha256 "$dest.part"
    if ($got -ne $m.sha256) { Move-Item -Force "$dest.part" "$dest.BADSHA"; throw "SHA256 MISMATCH $($m.file)" }
    Move-Item -Force "$dest.part" $dest; Write-Host "ok sha256 $dest"
  } else {
    $path = if ($m.repo_path) { $m.repo_path } else { Split-Path -Leaf ($m.file -replace '/', '\') }
    $url = "https://huggingface.co/$($m.repo)/resolve/main/$path"
    if (($Source -eq 'auto' -or $Source -eq 'mirror') -and $m.vps) {
      Get-Best "models/$($m.file)" $url $dest $m.sha256 $m.size $(if ($Source -eq 'mirror') { 'mirror' } else { 'auto' })
    } elseif ($Source -eq 'mirror') { throw "$($m.id) is not on the VPS mirror; use -Source auto or hf" }
    else { Get-Verified $url $dest $m.sha256 $m.size }
  }
}
Write-Host "`nDone. Verified files:"
foreach ($m in $want) { Write-Host "  $($m.set)  $($m.id)  $($m.file)" }
