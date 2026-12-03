# Launch copperline fully detached, with a PID file, a hard RSS ceiling and a
# state file written as the run progresses.
#
# Why detached: the previous long run was killed after 94 minutes and wrote
# nothing, because copperline only writes its board and report at its own stop and
# the run died with the turn's process tree. Start-Process with file redirection
# outlives the shell; an inline loop does not.
#
# Why a state file rather than polling stdout: the router's progress lines are
# free-form and its stdout is buffered, so "is it alive" and "is it working" are
# different questions. This records both every 20 s, so a later turn sees a trend.
param(
  [string]$Board = "work/owner-16C353FC/base.kicad_pcb",
  [string]$Run = "work/run7",
  [int]$Threads = 4,
  [int]$CeilingMB = 1100,
  [int]$TimeoutSeconds = 10800,
  [int]$Seed = 11
)
$ErrorActionPreference = "Stop"
$repo = "D:\CodeProjects\small-board"
Set-Location $repo
$dir = Join-Path $repo $Run
New-Item -ItemType Directory -Force -Path $dir | Out-Null

$name   = Split-Path $Run -Leaf
$out    = "$Run/route-$name.kicad_pcb"
$report = "$Run/route-$name.json"
$exe    = "D:\CodeProjects\router\build\router.exe"

$argv = @("route", $Board, "--seed", "$Seed", "--threads", "$Threads",
          "--output", $out, "--report", $report, "--no-board-echo",
          "--timeout", "$TimeoutSeconds", "--route-k", "1")

$sw = [System.Diagnostics.Stopwatch]::StartNew()
$p = Start-Process -FilePath $exe -ArgumentList $argv -WindowStyle Hidden -PassThru `
       -RedirectStandardOutput "$dir\out.log" -RedirectStandardError "$dir\err.log" `
       -WorkingDirectory $repo
$p.Id | Set-Content "$dir\run.pid"
"started pid $($p.Id) at $(Get-Date -f 'HH:mm:ss')" | Set-Content "$dir\history.log"
"started pid $($p.Id)" | Set-Content "$dir\state.json"

$ceiling = $CeilingMB
$peak = 0
$killed = $false
while (-not $p.HasExited) {
  Start-Sleep -Seconds 20
  $mb = 0
  try { $mb = [int]((Get-Process -Id $p.Id -ErrorAction Stop).WorkingSet64 / 1MB) } catch { break }
  if ($mb -gt $peak) { $peak = $mb }
  $free = [int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024)
  $logLen = 0
  if (Test-Path "$dir\out.log") { $logLen = (Get-Item "$dir\out.log").Length }
  $state = [ordered]@{
    t = (Get-Date -f "HH:mm:ss"); pid = $p.Id; rss_mb = $mb; peak_mb = $peak
    free_mb = $free; elapsed_s = [int]$sw.Elapsed.TotalSeconds; out_bytes = $logLen
  }
  $state | ConvertTo-Json -Compress | Set-Content "$dir\state.json"
  if ($mb -gt $ceiling) {
    "KILLED at $mb MB > ceiling $ceiling MB after $([int]$sw.Elapsed.TotalSeconds)s" |
      Add-Content "$dir\history.log"
    Stop-Process -Id $p.Id -Force
    $killed = $true
    break
  }
}
$p.WaitForExit()
$sw.Stop()
$code = if ($killed) { "killed" } else { $p.ExitCode }
"exit=$code wall=$([int]$sw.Elapsed.TotalSeconds)s peak=${peak}MB" | Add-Content "$dir\history.log"
"$code" | Set-Content "$dir\exit.txt"
foreach ($f in @($out, $report)) {
  if (Test-Path $f) {
    "OK $f $((Get-Item $f).Length)" | Add-Content "$dir\history.log"
  } else {
    "MISSING $f" | Add-Content "$dir\history.log"
  }
}