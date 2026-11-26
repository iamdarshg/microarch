# Sequential region router -- ONE router at a time, forever under the RAM cap.
#
# WHY A SECOND RUNNER EXISTS. `route_all_regions.ps1` gates on
# `(Get-Process router).Count -ge $MaxAtOnce`, and that gate is defeated by its
# own launch loop: the gate is checked, then `Start-Process pwsh` returns before
# the child has spawned `router.exe`, so the next iteration's count is still low
# and ten routers start at once. Measured: -MaxAtOnce 2 produced TEN processes
# totalling 1521 MB, over the user's 1.2 GB ceiling (m04697, m04702).
#
# This runner loops the regions in order and, for each one, WAITS for the count
# to reach zero before launching. Copperline's RSS grows with wall time as well as
# threads, so one-at-a-time also buys the longest run per region: measured peaks
# were 98 MB (gpio, 18 s), 140 MB (audio, 40 s), 151 MB (halow, 51 s) and
# 1072 MB (ddr, killed at 474 s). Two at a time is what crossed 1.2 GB, so the cap
# has to be enforced on the PROCESS COUNT, not on a concurrency target.
#
# Usage:  .\route_regions_seq.ps1 [-Timeout 900] [-Regions gpio,audio]
param(
    [int]$Timeout = 900,
    [string[]]$Regions = @("gpio", "audio", "halow", "storage", "camera",
                           "display", "wifi", "pmic", "powerin", "ddr")
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$dir = Join-Path $root "work\regions"
$runner = Join-Path $root "generators\run_copperline.ps1"

foreach ($r in $Regions) {
    $board = Join-Path $dir "$r.kicad_pcb"
    $out = Join-Path $dir "$r`_routed.kicad_pcb"
    $rep = Join-Path $dir "$r`_routed.json"
    $cfg = Join-Path $dir "$r`_rules.json"
    if (-not (Test-Path $board)) { Write-Output "skip $r (no region file)"; continue }
    if (-not (Test-Path $cfg)) { Write-Output "skip $r (no rules)"; continue }

    # WAIT FOR ZERO, not for "fewer than N".
    while ((Get-Process router -ErrorAction SilentlyContinue)) {
        Start-Sleep -Seconds 3
    }

    $log = Join-Path $dir "$r`_seq.log"
    Write-Output "[$(Get-Date -Format HH:mm:ss)] routing $r ..."
    & $runner -Board $board -Out $out -Report $rep -Threads 2 -CeilingMB 950 `
        -Extra "--config $cfg --timeout $Timeout" *> $log
    $tail = Get-Content $log -Tail 2
    $ok = (Test-Path $out) -and (Test-Path $rep)
    Write-Output ("  {0}: {1}  ({2})" -f $r, $(if ($ok) { "DONE" } else { "no output" }),
                  ($tail -join " "))
}

Write-Output "all regions attempted"