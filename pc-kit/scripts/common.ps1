# Shared paths and helpers. Dot-source from the other scripts:  . "$PSScriptRoot\common.ps1"
# Nothing here needs admin. Everything binds 127.0.0.1 only.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Kit      = Split-Path -Parent $PSScriptRoot
$Data     = Join-Path $env:APPDATA 'Arcis'            # arcis.exe data (house models, library) + hearth
$Local    = Join-Path $env:LOCALAPPDATA 'Arcis'       # big, non-roaming: binaries, LLM weights, logs, pids
$Bin      = Join-Path $Local 'bin'
$LlmDir   = Join-Path $Local 'llm'
$LlamaDir = Join-Path $Local 'llama'
$RunDir   = Join-Path $Local 'run'
$LogDir   = Join-Path $Local 'logs'
$Hearth   = Join-Path $Data 'hearth'
$Manifest = Get-Content (Join-Path $Kit 'manifest\models.json') -Raw | ConvertFrom-Json
$Vps      = 'NEW_VPS'
# Ports on this PC (all 127.0.0.1)
$P = @{ arcis = 9090; chat = 8096; plus = 8081; embed = 8110; botd = 8130; vpsEngine = 18080; vpsBot = 18130 }
foreach ($d in @($Data, $Local, $Bin, $LlmDir, $LlamaDir, $RunDir, $LogDir)) { New-Item -ItemType Directory -Force -Path $d | Out-Null }

function Get-Sha256([string]$Path) { (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash.ToLower() }

function Test-Sha256([string]$Path, [string]$Expected) {
  if (-not (Test-Path -LiteralPath $Path)) { return $false }
  return (Get-Sha256 $Path) -eq $Expected.ToLower()
}

# Download with resume (curl.exe ships with Windows 10 1803+), then verify sha256. Bad files are renamed, never used.
function Get-Verified([string]$Url, [string]$Dest, [string]$Sha256, [long]$Size = 0) {
  if (Test-Sha256 $Dest $Sha256) { Write-Host "ok (already verified) $Dest"; return }
  New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Dest) | Out-Null
  $part = "$Dest.part"
  Write-Host "downloading $Url"
  & curl.exe -L --fail --retry 5 --retry-delay 10 -C - -o $part $Url
  if ($LASTEXITCODE -ne 0) { throw "download failed ($LASTEXITCODE): $Url" }
  if ($Size -gt 0 -and (Get-Item -LiteralPath $part).Length -ne $Size) { throw "size mismatch for $part (want $Size); re-run to resume" }
  $got = Get-Sha256 $part
  if ($got -ne $Sha256.ToLower()) {
    Move-Item -Force $part "$Dest.BADSHA"
    throw "SHA256 MISMATCH $Dest`n want $Sha256`n got  $got`n (kept as .BADSHA, not used)"
  }
  Move-Item -Force $part $Dest
  Write-Host "ok sha256 $Dest"
}

function Save-Pid([string]$Name, [int]$ProcId) { Set-Content -Path (Join-Path $RunDir "$Name.pid") -Value $ProcId }

# Stop exactly the PID we started (and only if it is still that program). No name-based kills.
function Stop-ByPid([string]$Name, [string]$ExpectExe) {
  $f = Join-Path $RunDir "$Name.pid"
  if (-not (Test-Path $f)) { Write-Host "${Name}: no pid file"; return }
  $procId = [int](Get-Content $f)
  $p = Get-Process -Id $procId -ErrorAction SilentlyContinue
  if ($p -and ($p.Path -like "*$ExpectExe")) { Stop-Process -Id $procId; Write-Host "${Name}: stopped pid $procId" }
  else { Write-Host "${Name}: pid $procId not running (or not $ExpectExe); nothing stopped" }
  Remove-Item $f -Force
}

function Test-Http([string]$Url, [int]$TimeoutSec = 3) {
  try { $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec $TimeoutSec -Uri $Url; return $r.StatusCode -eq 200 } catch { return $false }
}

function Test-PortFree([int]$Port) {
  -not (Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
}

# ---- track F (26): VPS mirror first, then the public source (Hugging Face / GitHub); sha256 is checked either way.
# The mirror is the read-only sftp outbox of the restricted 'arcispc' account (vps/add-pc-access.sh): no new port.
$MirrorUser = 'arcispc'
$MirrorKey  = "$env:USERPROFILE\.ssh\arcis_pc_ed25519"
function Test-Mirror {
  if (-not (Test-Path $MirrorKey) -or -not (Get-Command sftp.exe -ErrorAction SilentlyContinue)) { return $false }
  $r = "ls mirror/MANIFEST.sha256" | & sftp.exe -q -o BatchMode=yes -o ConnectTimeout=8 -i $MirrorKey -b - "$MirrorUser@$Vps" 2>$null
  return ($LASTEXITCODE -eq 0)
}
function Get-FromMirror([string]$Rel, [string]$Dest, [string]$Sha256) {
  if (Test-Sha256 $Dest $Sha256) { Write-Host "ok (already verified) $Dest"; return $true }
  New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Dest) | Out-Null
  Write-Host "mirror: arcispc@${Vps}:mirror/$Rel"
  "reget `"mirror/$Rel`" `"$Dest.part`"" | & sftp.exe -q -o BatchMode=yes -i $MirrorKey -b - "$MirrorUser@$Vps"
  if ($LASTEXITCODE -ne 0) { Write-Warning "mirror get failed for $Rel"; return $false }
  $got = Get-Sha256 "$Dest.part"
  if ($got -ne $Sha256.ToLower()) { Move-Item -Force "$Dest.part" "$Dest.BADSHA"; Write-Warning "mirror SHA256 MISMATCH $Rel (kept as .BADSHA)"; return $false }
  Move-Item -Force "$Dest.part" $Dest; Write-Host "ok sha256 (mirror) $Dest"; return $true
}
# -Source auto: mirror if reachable, else public URL.  mirror: mirror only.  public: public URL only.
function Get-Best([string]$Rel, [string]$Url, [string]$Dest, [string]$Sha256, [long]$Size = 0, [string]$Source = 'auto') {
  if ($Source -ne 'public') {
    if (-not $script:MirrorUp) { $script:MirrorUp = if (Test-Mirror) { 'yes' } else { 'no' } }
    if ($script:MirrorUp -eq 'yes' -and (Get-FromMirror $Rel $Dest $Sha256)) { return }
    if ($Source -eq 'mirror') { throw "mirror-only download failed: $Rel" }
    if ($script:MirrorUp -ne 'yes') { Write-Host "VPS mirror not reachable (no arcispc key yet?); using $Url" }
  }
  Get-Verified $Url $Dest $Sha256 $Size
}
