# Step 1a: llama.cpp llama-server for Windows, pinned release, sha256-verified.
#   -Build cpu     (default; safe with a slow/unknown GPU)
#   -Build vulkan  (most AMD/Intel/NVIDIA GPUs; then use -Gpu in 30-start-llm.ps1)
#   -Build cuda    (NVIDIA only, ~750 MB with runtime)
#   -Source auto (default: VPS mirror via arcispc sftp, else GitHub) | mirror | public
param([ValidateSet('cpu','vulkan','cuda')] [string]$Build = 'cpu', [ValidateSet('auto','mirror','public')] [string]$Source = 'auto')
. "$PSScriptRoot\common.ps1"
$L = $Manifest.llama_cpp; $tag = $L.tag; $a = $L.$Build
$base = "https://github.com/ggml-org/llama.cpp/releases/download/$tag"
$zip = Join-Path $LlamaDir $a.file
Get-Best "llama.cpp/$tag/$($a.file)" "$base/$($a.file)" $zip $a.sha256 $a.size $Source
$dest = Join-Path $LlamaDir "$tag-$Build"
if (-not (Test-Path (Join-Path $dest 'llama-server.exe'))) { Expand-Archive -Force -Path $zip -DestinationPath $dest }
if ($Build -eq 'cuda') {
  $rt = $a.runtime; $rz = Join-Path $LlamaDir $rt.file
  Get-Best "llama.cpp/$tag/$($rt.file)" "$base/$($rt.file)" $rz $rt.sha256 $rt.size $Source
  Expand-Archive -Force -Path $rz -DestinationPath $dest
}
$exe = Get-ChildItem -Path $dest -Recurse -Filter llama-server.exe | Select-Object -First 1
if (-not $exe) { throw "llama-server.exe not found under $dest" }
Set-Content -Path (Join-Path $LlamaDir 'current.txt') -Value $exe.FullName
& $exe.FullName --version
Write-Host "llama-server ready: $($exe.FullName)"
