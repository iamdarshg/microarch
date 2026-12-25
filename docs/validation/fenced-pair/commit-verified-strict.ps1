param([Parameter(Mandatory=$true)][string]$Root,[Parameter(Mandatory=$true)][string]$Stage,[Parameter(Mandatory=$true)][string]$ExpectedHead,[Parameter(Mandatory=$true)][string]$ExpectedRawSha,[Parameter(Mandatory=$true)][string]$ExpectedCandidateSha,[Parameter(Mandatory=$true)][int]$PreviousOpens,[Parameter(Mandatory=$true)][int]$ExpectedOpens,[Parameter(Mandatory=$true)][string]$Message,[switch]$EvidenceOnly)
$ErrorActionPreference='Stop'
$rel='kicad/small-board/small-board.kicad_pcb';$b=Join-Path $Root $rel;$c=Join-Path $Stage 'filled-candidate.kicad_pcb';$p=Join-Path $Stage 'filled-candidate.json'
$v=Get-Content -LiteralPath (Join-Path $Stage 'validation-receipt.json') -Raw|ConvertFrom-Json;$n=Get-Content -LiteralPath (Join-Path $Stage 'native-cumulative-receipt.json') -Raw|ConvertFrom-Json
# Reject missing values explicitly; null is never a passed gate.
if($v.strictGate -ne $true -or $v.priorCanonicalOpens -ne $PreviousOpens -or $v.refilledBaseOpens -ne $PreviousOpens -or $v.newOpens -ne $ExpectedOpens -or $ExpectedOpens -ge $PreviousOpens -or $v.newVsRefill -ne 0 -or $v.newVsPriorCanonical -ne 0 -or $v.candidateSha -ne $ExpectedCandidateSha -or $v.candidateReportSha -ne (Get-FileHash -LiteralPath $p).Hash){throw 'strict receipt mismatch'}
if($n.baseSha -ne $ExpectedRawSha -or $n.candidateSha -ne $ExpectedCandidateSha -or $n.allExistingObjects -le 0 -or $n.newObjects -le 0 -or $n.newFullyConnected -ne $n.newObjects -or $null -eq $n.regressions -or $null -eq $n.newDangling -or @($n.regressions).Count -ne 0 -or @($n.newDangling).Count -ne 0){throw 'all-object receipt mismatch'}
if((Get-FileHash -LiteralPath $c).Hash -ne $ExpectedCandidateSha -or (Get-FileHash -LiteralPath (Join-Path $Stage 'filled-base.kicad_pcb')).Hash -ne $ExpectedRawSha){throw 'artifact SHA mismatch'}
& python (Join-Path $PSScriptRoot 'semantic-strict.py') (Join-Path $Stage 'candidate.kicad_pcb') $c
if($LASTEXITCODE -ne 0){throw 'semantic mismatch; no auto commit'}
if($EvidenceOnly){Write-Output 'EVIDENCE_PRECHECK_PASS_NOT_A_MERGE';return}
$m=[Threading.Mutex]::new($false,'Global\KhanMicroArchNativeDRC-Dec26');$t=$false
try{$t=$m.WaitOne(180000);if(!$t){throw 'native mutex timeout'};& 'C:\Program Files\KiCad\9.0\bin\python.exe' (Join-Path $PSScriptRoot 'verify-intended-seven-through-vias.py') $Stage;if($LASTEXITCODE -ne 0){throw 'seven intended paths rejected'}}finally{if($t){$m.ReleaseMutex()};$m.Dispose()}
if((git -C $Root rev-parse HEAD) -ne $ExpectedHead -or ((git -C $Root ls-remote origin refs/heads/main) -split '\s+')[0] -ne $ExpectedHead -or @(git -C $Root status --porcelain).Count -ne 0 -or (Get-FileHash -LiteralPath $b).Hash -ne $ExpectedRawSha -or (Get-FileHash -LiteralPath $c).Hash -ne $ExpectedCandidateSha){throw 'canonical changed; preserve stage'}
Copy-Item -LiteralPath $c -Destination $b
& git -C $Root add -- $rel;if($LASTEXITCODE -ne 0 -or (git -C $Root diff --cached --name-only) -ne $rel){throw 'stage mismatch'}
& git -C $Root commit -m $Message;if($LASTEXITCODE -ne 0){throw 'commit rejected'}
& git -C $Root push origin HEAD:refs/heads/main;if($LASTEXITCODE -ne 0){throw 'push rejected; inspect safely'}
$h=git -C $Root rev-parse HEAD;$remote=((git -C $Root ls-remote origin refs/heads/main) -split '\s+')[0];if($h -ne $remote -or (Get-FileHash -LiteralPath $b).Hash -ne $ExpectedCandidateSha){throw 'remote or artifact mismatch'}
[pscustomobject]@{head=$h;boardBlob=(git -C $Root rev-parse ('HEAD:'+$rel));boardSha=$ExpectedCandidateSha;before=$PreviousOpens;after=$ExpectedOpens;reportSha=(Get-FileHash -LiteralPath $p).Hash;nativeReceiptSha=(Get-FileHash -LiteralPath (Join-Path $Stage 'native-cumulative-receipt.json')).Hash;sevenPathsSha=(Get-FileHash -LiteralPath (Join-Path $Stage 'seven-functional-paths.json')).Hash}|ConvertTo-Json -Compress
