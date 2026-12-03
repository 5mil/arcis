# Step 4: verification checklist (read-only). Prints PASS/FAIL/SKIP for each item.
. "$PSScriptRoot\common.ps1"
$r = @()
function Check($name, [scriptblock]$t) { try { $ok = & $t } catch { $ok = $false }; $s = $(if ($ok -eq $null) { 'SKIP' } elseif ($ok) { 'PASS' } else { 'FAIL' }); $script:r += [pscustomobject]@{Check = $name; Result = $s}; }
function Post($url, $body) { Invoke-RestMethod -Uri $url -Method Post -ContentType 'application/json' -Body ($body | ConvertTo-Json -Depth 6) -TimeoutSec 120 }
$chat = "http://127.0.0.1:$($P.chat)"
Check 'llama.cpp build verified (current.txt)' { Test-Path (Join-Path $Local 'llama\current.txt') }
Check 'chat model :8096 /health'               { Test-Http "$chat/health" }
Check 'chat model answers (/v1/chat)'           { $a = Post "$chat/v1/chat/completions" @{model='qwen3-4b-instruct'; messages=@(@{role='user'; content='Reply with the single word: ready'}); max_tokens=8}; $a.choices[0].message.content -match 'ready' }
Check 'embedding :8110'                         { if (-not (Test-Http "http://127.0.0.1:$($P.embed)/health")) { return $null }; $e = Post "http://127.0.0.1:$($P.embed)/v1/embeddings" @{input='hearth'}; $e.data[0].embedding.Count -gt 100 }
Check 'plus/max model :8081 (optional)'         { if (Test-Http "http://127.0.0.1:$($P.plus)/health") { $true } else { $null } }
Check 'tunnel: VPS engine via 127.0.0.1:18080'  { Test-Http "http://127.0.0.1:$($P.vpsEngine)/health" }
Check 'tunnel: VPS arcis-botd via :18130'       { (Invoke-RestMethod "http://127.0.0.1:$($P.vpsBot)/health" -TimeoutSec 5).paper_only -eq $true }
Check 'listeners are loopback-only'             { $bad = Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object { $_.LocalPort -in $P.Values -and $_.LocalAddress -notin @('127.0.0.1','::1') }; -not $bad }
Check 'hearth present'                          { Test-Path (Join-Path $Hearth '*') }
Check 'PC arcis-botd :8130 health'              { (Invoke-RestMethod "http://127.0.0.1:$($P.botd)/health" -TimeoutSec 5).paper_only -eq $true }
Check 'PC arcis-botd chat (local first)'        { $a = Post "http://127.0.0.1:$($P.botd)/chat" @{message='Say ok'; session='pc-verify'; memory=$false}; [bool]$a.reply }
Check 'PC botd answered_by = pc (track F)'      { $a = Post "http://127.0.0.1:$($P.botd)/chat" @{message='Say ok'; session='pc-verify'; memory=$false}; Write-Host "   answered by: $($a.answered_by)"; if ($a.answered_by -eq $null) { return $null }; $a.answered_by -eq 'pc' }
Check 'VPS mirror reachable (track F)'          { if (-not (Test-Path $MirrorKey)) { return $null }; Test-Mirror }
Check 'arcis.exe :9090 up'                      { Test-Http "http://127.0.0.1:$($P.arcis)/" }
Check 'arcis.exe health mode'                   { $h = Invoke-RestMethod "http://127.0.0.1:$($P.arcis)/health" -TimeoutSec 5; Write-Host "   arcis mode: $($h.mode)"; $h.mode -in @('local-llm','vps-llm') }
$r | Format-Table -AutoSize
Write-Host "Failover drill (manual): .\30-start-llm.ps1 -Stop ; re-run this script -> 'arcis.exe health mode' should show vps-llm and botd chat still answers; then .\30-start-llm.ps1 again."
