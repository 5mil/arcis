# Step 1d: run arcis.exe with real local models (ITEM-2). Two options:
#   .\60-arcis.ps1 -Exe local1   (kit build v0.7.0+local1: /infer -> llama-server :8096 -> VPS :18080 -> embedded library)
#   .\60-arcis.ps1 -Exe stock    (your v0.7.0: unchanged, library-only chat; still benefits from pre-staged house files)
# Both: ARCIS_NO_PULL=1 so nothing is fetched from Hugging Face at startup. Data stays %APPDATA%\Arcis.
param([ValidateSet('local1','stock')] [string]$Exe = 'local1', [string]$StockPath = "$env:USERPROFILE\Desktop\arcis.exe", [switch]$Stop)
. "$PSScriptRoot\common.ps1"
if ($Stop) { Stop-ByPid 'arcis' 'arcis*.exe'; return }
if ($Exe -eq 'local1') {
  $src = Join-Path $Kit 'bin\arcis-local1.exe'
  $want = ((Get-Content (Join-Path $Kit 'bin\SHA256SUMS')) | Where-Object { $_ -match 'arcis-local1.exe' }) -split '\s+' | Select-Object -First 1
  if ((Get-Sha256 $src) -ne $want) { throw "kit arcis-local1.exe sha256 mismatch" }
  $path = Join-Path $Bin 'arcis-local1.exe'; Copy-Item -Force $src $path
} else { $path = $StockPath; if (-not (Test-Path $path)) { throw "stock arcis.exe not found at $path (pass -StockPath)" } }
$env:ARCIS_NO_PULL = '1'
$env:ARCIS_LLM_URL = "http://127.0.0.1:$($P.chat)"
$env:ARCIS_LLM_FALLBACK = "http://127.0.0.1:$($P.vpsEngine)"
$env:ARCIS_LLM_MODEL = 'qwen3-4b-instruct'
$p = Start-Process -FilePath $path -ArgumentList @('--port', $P.arcis) -PassThru
Save-Pid 'arcis' $p.Id
Start-Sleep 2
Write-Host "arcis.exe ($Exe) pid $($p.Id) on http://127.0.0.1:$($P.arcis)/ ; status line should read local-llm (or vps-llm / embedded)"
