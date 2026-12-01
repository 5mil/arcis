# Step 1c: start llama-server(s) on 127.0.0.1 only. Logs in %LOCALAPPDATA%\Arcis\logs, pids in ...\run.
#   .\30-start-llm.ps1                 core chat (qwen3-4b-instruct :8096) + embeddings (:8110)
#   .\30-start-llm.ps1 -Plus           also gpt-oss-20b on :8081 (needs ~16 GB free RAM)
#   .\30-start-llm.ps1 -Max qwen3-30b-a3b-instruct   run that model on :8081 instead of gpt-oss-20b
#   -Gpu  offload layers (vulkan/cuda build only); -Threads N (default = physical cores)
param([switch]$Plus, [string]$Max = '', [switch]$Gpu, [int]$Threads = 0, [switch]$NoEmbed, [switch]$Stop)
. "$PSScriptRoot\common.ps1"
if ($Stop) { Get-ChildItem $RunDir -Filter 'llm-*.pid' -ErrorAction SilentlyContinue | ForEach-Object { Stop-ByPid $_.BaseName 'llama-server.exe' }; return }
$server = (Get-Content (Join-Path $LlamaDir 'current.txt') -ErrorAction Stop).Trim()
if ($Threads -le 0) { $Threads = (Get-CimInstance Win32_Processor | Measure-Object -Property NumberOfCores -Sum).Sum }
function Start-Llm([string]$Id, [int]$Port, [string[]]$Extra) {
  $m = $Manifest.models | Where-Object { $_.id -eq $Id }
  $file = Join-Path $LlmDir $m.file
  if (-not (Test-Sha256 $file $m.sha256)) { throw "$Id weights missing or not verified; run 20-get-models.ps1" }
  if (Test-Http "http://127.0.0.1:$Port/health") { Write-Host "$Id already up on :$Port"; return }
  if (-not (Test-PortFree $Port)) { throw "port $Port busy" }
  $argv = @('-m', "`"$file`"", '--host', '127.0.0.1', '--port', $Port, '-t', $Threads, '--alias', $Id, '-np', '1') + $Extra
  if ($Gpu) { $argv += @('-ngl', '99') }
  $p = Start-Process -FilePath $server -ArgumentList $argv -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $LogDir "$Id.out.log") -RedirectStandardError (Join-Path $LogDir "$Id.err.log")
  Save-Pid "llm-$Id" $p.Id
  for ($i = 0; $i -lt 120; $i++) { if (Test-Http "http://127.0.0.1:$Port/health") { Write-Host "$Id up on 127.0.0.1:$Port (pid $($p.Id))"; return }; Start-Sleep 2 }
  throw "$Id did not become healthy; see $LogDir\$Id.err.log"
}
Start-Llm 'qwen3-4b-instruct' $P.chat @('-c', '8192', '--jinja')
if (-not $NoEmbed) { Start-Llm 'qwen3-embedding-0.6b' $P.embed @('-c', '8192', '--embedding') }
if ($Max) { Start-Llm $Max $P.plus @('-c', '8192', '--jinja') }
elseif ($Plus) { Start-Llm 'gpt-oss-20b' $P.plus @('-c', '16384', '--jinja') }
