param(
 [Parameter(Mandatory=$true)][string]$Root,
 [Parameter(Mandatory=$true)][string]$Stage,
 [Parameter(Mandatory=$true)][string]$ExpectedHead,
 [Parameter(Mandatory=$true)][string]$ExpectedRawSha,
 [Parameter(Mandatory=$true)][string]$PreviousReport,
 [Parameter(Mandatory=$true)][int]$PreviousOpens
)
$ErrorActionPreference='Stop'
$rel='kicad/small-board/small-board.kicad_pcb'
$current=Join-Path $Root $rel
if((git -C $Root rev-parse HEAD) -ne $ExpectedHead -or (Get-FileHash -LiteralPath $current).Hash -ne $ExpectedRawSha){throw 'Current canonical changed'}
if(@(git -C $Root status --porcelain).Count -ne 0){throw 'Canonical working tree not clean'}
$rawCandidate=Join-Path $Stage 'candidate.kicad_pcb'
if(!(Test-Path -LiteralPath $rawCandidate)){throw 'Candidate missing'}
Copy-Item -LiteralPath $current -Destination (Join-Path $Stage 'base.kicad_pcb')
foreach($n in @('base','candidate','filled-base','filled-candidate')) {
 foreach($ext in @('kicad_pro','kicad_dru')){
  $source=Join-Path $Root ('kicad\small-board\small-board.'+$ext)
  if(Test-Path -LiteralPath $source){Copy-Item -LiteralPath $source -Destination (Join-Path $Stage ($n+'.'+$ext)) -Force}
 }
}
$m=[Threading.Mutex]::new($false,'Global\KhanMicroArchNativeDRC-Dec26');$taken=$false
$counts=@{}
try {
 $taken=$m.WaitOne(180000);if(!$taken){throw 'Native solver mutex timeout'}
 & python (Join-Path $PSScriptRoot 'native-pair-resource-fenced.py') $Stage
 if($LASTEXITCODE -ne 0){throw 'Resource-fenced native pair failed; preserve outputs'}
 & python --version | Out-Null
 & 'C:\Program Files\KiCad\9.0\bin\python.exe' (Join-Path $PSScriptRoot 'native-state-monotonic-audit.py') $Stage
 if($LASTEXITCODE -ne 0){throw 'Native all-object monotonicity failed; preserve exact receipt'}
 } finally {if($taken){$m.ReleaseMutex()};$m.Dispose()}
& python (Join-Path $PSScriptRoot 'verify-report.py') $Stage $PreviousReport $PreviousOpens
if($LASTEXITCODE -ne 0){throw 'Report gate not accepted; preserve candidate'}
& python (Join-Path $PSScriptRoot 'semantic-strict.py') $rawCandidate (Join-Path $Stage 'filled-candidate.kicad_pcb')
if($LASTEXITCODE -ne 0){throw 'Semantic comparison did not run'}



