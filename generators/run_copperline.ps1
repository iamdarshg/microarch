# Run copperline with a hard RSS ceiling.
#
# Why this exists: copperline's kRouterMemoryBudgetBytes (600 MB) only bounds the
# batch width decision. Measured on this board, an unbounded run with
# --threads 12 reached 1588 MB RSS, over the 1.2 GB per-process cap the user set
# (two other agents share this machine). The router has no --memory flag, so the
# only way to honour the cap is to watch it and kill it.
#
# Usage:  .\run_copperline.ps1 -Board <in.kicad_pcb> -Out <out.kicad_pcb> `
#                              -Report <report.json> -Threads 4 -Extra "--timeout 900 --route-k 1"
#
# Notes:
#  - Reports peak RSS and whether the output landed, so a kill is visible.
#  - Kills by PID only (never by image name): another agent may run its own router.

param(
  [Parameter(Mandatory=$true)][string]$Board,
  [Parameter(Mandatory=$true)][string]$Out,
  [Parameter(Mandatory=$true)][string]$Report,
  [int]$Threads = 4,
  [int]$CeilingMB = 1100,
  [string]$Extra = "",
  [int]$Seed = 42
)

$ErrorActionPreference = "Stop"
$exe = "D:\CodeProjects\router\build\router.exe"
if (-not (Test-Path $exe)) { throw "copperline not built at $exe" }
if (Test-Path $Out) { Remove-Item $Out -Force }
if (Test-Path $Report) { Remove-Item $Report -Force }

# NO --json: with it the router dumps the whole report to stdout (1.4-40 KB),
# which is pure context waste when --report already writes the same data to a
# file. Learning from a run that printed 40 KB of nested JSON for 8 nets.
$argv = @("route", $Board, "--seed", $Seed, "--threads", $Threads,
          "--output", $Out, "--report", $Report, "--no-board-echo")
if ($Extra -ne "") { $argv += ($Extra -split '\s+' | Where-Object { $_ -ne "" }) }

Write-Output ("argv: " + ($argv -join " "))
$sw = [System.Diagnostics.Stopwatch]::StartNew()
$proc = Start-Process -FilePath $exe -ArgumentList $argv -NoNewWindow -PassThru
$peak = 0
$killed = $false

while (-not $proc.HasExited) {
  Start-Sleep -Milliseconds 1500
  try {
    $p = Get-Process -Id $proc.Id -ErrorAction Stop
    $mb = [int]($p.WorkingSet64 / 1MB)
    if ($mb -gt $peak) { $peak = $mb }
    if ($mb -gt $CeilingMB) {
      Write-Output ("KILL at " + $mb + " MB > ceiling " + $CeilingMB + " MB")
      Stop-Process -Id $proc.Id -Force
      $killed = $true
      break
    }
  } catch { break }
}
$proc.WaitForExit()
$sw.Stop()

$code = if ($killed) { "killed" } else { $proc.ExitCode }
Write-Output ("exit=" + $code + "  wall=" + [int]$sw.Elapsed.TotalSeconds + "s  peakRSS=" + $peak + "MB")

foreach ($f in @($Out, $Report)) {
  if (Test-Path $f) { Write-Output ("OK  " + (Split-Path $f -Leaf) + "  " + (Get-Item $f).Length + " bytes") }
  else { Write-Output ("MISSING  " + (Split-Path $f -Leaf)) }
}