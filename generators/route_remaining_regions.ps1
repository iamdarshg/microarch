# Route every region that does not yet have a routed file, one at a time, with a
# timeout short enough that the router reaches its own deadline and WRITES.
#
# WHY THE TIMEOUT MUST BE SHORT AND WHY THE CEILING MUST BE HIGH
# --------------------------------------------------------------
# copperline has no --memory flag (see run_copperline.ps1), so the ceiling is
# enforced by watching RSS and killing. Two different failures were measured and
# they need opposite settings:
#
#   * ceiling too LOW  -> the kill lands mid-route and the run writes NOTHING.
#     Measured: storage killed at 1488 MB, display 1368, camera 955, halow 1089,
#     halow again at 717 MB with -CeilingMB 700 -- all produced no output file.
#
#   * --timeout too LONG -> the run is still computing long past the point where
#     a shorter run would have saved. Measured on the whole-board GND-fenced
#     problem: 2011 CPU-seconds, ~2100 s wall, no output, killed by hand.
#     Whereas --timeout 240 run wrote output at 241 s and --timeout 900 wrote at
#     901 s in earlier whole-board attempts.
#
# So: one thread (300-830 MB measured), ceiling 1150 MB, timeout 300 s. A region
# that has not converged in 300 s saves a partial route, which is what the merge
# consumes anyway -- partial copper that is short-free is worth more than no
# copper at all.
param(
    [string]$RegionList = 'halow,storage,camera,display,pmic,powerin,ddr',
    [int]$Timeout = 300,
    [int]$CeilingMB = 1150
)
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $root

# the list comes from the caller so a partial re-run is one argument, not an edit
$regions = $RegionList -split ',' | ForEach-Object { $_.Trim() }
$runner  = Join-Path $root 'generators\run_copperline.ps1'

foreach ($r in $regions) {
    $board = "work\regions\$r.kicad_pcb"
    if (-not (Test-Path $board)) { Write-Output "$r : no region file, skipped"; continue }

    # Wait for any remaining router so the RAM cap holds across regions.
    while (Get-Process router -ErrorAction SilentlyContinue) { Start-Sleep -Seconds 3 }

    $cfg = "work\regions\${r}_rules.json"
    $out = "work\regions\${r}_routed.kicad_pcb"
    $rep = "work\regions\${r}_routed.json"

    Write-Output "=== $r ==="
    # 2>$null matters: copperline writes one `router: import: non-Manhattan
    # segment imported as-is` line per pre-routed track, which on an accumulated
    # board is hundreds of lines that bury the three lines this script exists to
    # print. Hiding stderr is only safe because the yes/no below is a file test.
    & $runner -Board $board -Out $out -Report $rep -Threads 1 -CeilingMB $CeilingMB `
        -Extra "--config $cfg --timeout $Timeout" 2>$null |
        Where-Object { $_ -is [string] -and $_ -match 'exit=|peakRSS|WROTE|MISSING|KILL' } |
        ForEach-Object { Write-Output "  $_" }

    if (Test-Path $out) {
        Write-Output "  $r routed file present"
    } else {
        Write-Output "  $r produced NO output"
    }
}
Write-Output "=== sweep done ==="