# Assemble the final board from the routed regions, in the one order that works.
#
# WHY AN ORDER AND NOT A SEQUENCE OF AD-HOC COMMANDS. Six steps have to happen in
# a specific order, and three of the orders were measured wrong:
#
#   strip GND vias -> merge regions -> fill -> prune shorts -> stitch -> fill
#
#   * GND vias must be stripped BEFORE the merge. They are a 2 mm stitching grid
#     laid over the whole surface, so they sit in the path of every region's
#     copper; leaving them in made gnd_clear_check report 13.5% keepable and made
#     the merge produce 199-201 shorts. They serve no purpose until routing is
#     done, because their job is tying planes that already exist.
#   * fill must come BEFORE prune. prune_shorts deletes a track when DRC says it
#     shorts; without a filled pour DRC cannot see a pour short, so pruning first
#     deletes nothing and the shorts reappear the moment the pour fills.
#   * stitch must come AFTER prune. Stitching adds vias in the gaps between
#     copper; run it first and prune deletes 189 of them as colliding with signal
#     copper that later moves (measured: 660 vias -> 428).
#   * the final fill is not optional: stitching and pruning both change the
#     obstacles the filler sees.
#
# Every step is a separate python process. That is not tidiness: `board.Remove()`
# corrupts this pcbnew build's SWIG wrapper for the rest of the interpreter, and
# `ZONE_FILLER` raises STATUS_ACCESS_VIOLATION once the board carries ~800
# segments and 400 vias. One process per step is the only arrangement that holds.
#
# Usage:
#   .\assemble_final.ps1                     # from the current project board
#   .\assemble_final.ps1 -Base work\m7.kicad_pcb
#   .\assemble_final.ps1 -Out work\final2.kicad_pcb -Regions gpio,camera
param(
    [string]$Base = "",
    [string]$Out = "",
    [string[]]$Regions = @("storage", "gpio", "audio", "camera", "display",
                           "halow", "wifi", "pmic", "powerin", "ddr")
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$py = "C:\Program Files\KiCad\9.0\bin\python.exe"
$drc = "C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
if (-not $Base) { $Base = Join-Path $root "kicad\small-board\small-board.kicad_pcb" }
if (-not $Out)  { $Out  = Join-Path $root "work\final.kicad_pcb" }

# DRC reads <basename>.kicad_dru and <basename>.kicad_pro from beside the input.
# On a bare copy those are absent and the numbers are meaningless -- measured: an
# unmodified copy of the board reported via_diameter 6 -> 199 purely from the
# missing .dru. So every working copy gets the rules copied with it.
function Copy-Rules([string]$from, [string]$to) {
    $d = [System.IO.Path]::ChangeExtension($from, ".kicad_dru")
    if (Test-Path $d) { Copy-Item $d ([System.IO.Path]::ChangeExtension($to, ".kicad_dru")) -Force }
    $p = [System.IO.Path]::ChangeExtension($from, ".kicad_pro")
    if (Test-Path $p) { Copy-Item $p ([System.IO.Path]::ChangeExtension($to, ".kicad_pro")) -Force }
}

function Step([string]$label, [scriptblock]$body) {
    Write-Output "== $label"
    $sw = [Diagnostics.Stopwatch]::StartNew()
    & $body
    Write-Output ("   {0:N1}s" -f $sw.Elapsed.TotalSeconds)
}

$work = Join-Path $root "work"

Step "1/7 strip GND vias from the base" {
    & $py -u -X utf8 (Join-Path $root "generators\strip_gnd_vias.py") $Base $Out 2>&1 |
        Where-Object { $_ -match "removed|saved" }
    Copy-Rules $Base $Out
}

Step "2/7 merge routed regions" {
    $env:MERGE_TARGET = $Out
    $rg = ($Regions -join ",")
    & $py -u -X utf8 (Join-Path $root "generators\merge_regions.py") --force --regions $rg 2>&1 |
        Where-Object { $_ -match "segments|adding|refused|no routed" }
}

Step "3/7 fill zones" {
    & $py -u -X utf8 (Join-Path $root "generators\fill_zones.py") $Out 2>&1 |
        Where-Object { $_ -match "outlines|saved" }
}

Step "4/7 prune shorts to zero" {
    # One pass per process: board.Remove() corrupts the wrapper, so the loop has to
    # live out here and the count has to be read from the report, not from a live
    # board object.
    for ($i = 0; $i -lt 16; $i++) {
        $log = & $py -u -X utf8 (Join-Path $root "generators\prune_shorts.py") 1 2>&1 |
            Where-Object { $_ -match "short|deleted|FINAL|saved" }
        $log | Select-Object -Last 2
        if ($log -match "FINAL: 0 short|no shorts left|nothing deletable") { break }
    }
}

Step "5/7 stitch ground" {
    & $py -u -X utf8 (Join-Path $root "generators\gnd_stitch.py") 2>&1 |
        Where-Object { $_ -match "added|skipped|saved" }
}

Step "6/7 ground via-in-pad" {
    & $py -u -X utf8 (Join-Path $root "generators\gnd_via_in_pad.py") 2>&1 |
        Where-Object { $_ -match "pairs|blocked|saved" }
}

Step "7/7 final fill + rules + measure" {
    & $py -u -X utf8 (Join-Path $root "generators\fill_zones.py") $Out 2>&1 |
        Where-Object { $_ -match "outlines|saved" }
    & $py -u -X utf8 (Join-Path $root "generators\apply_rules.py") $Out 2>&1 |
        Where-Object { $_ -match "nets|class" }
    & $py -u -X utf8 (Join-Path $root "generators\apply_rules.py") --settings 2>&1 |
        Where-Object { $_ -match "clearance" }
}

Write-Output "== DRC"
$rpt = [System.IO.Path]::ChangeExtension($Out, ".rpt")
& $drc pcb drc --severity-all --units mm -o $rpt $Out 2>&1 |
    Select-String "Found" | Select-Object -First 2
& $py -u -X utf8 (Join-Path $root "generators\erc_summary.py") $rpt 2>&1 |
    Where-Object { $_ -match "^\s+\w+\s+\d+" } | Select-Object -First 16

Write-Output "== coverage"
& $py -u -X utf8 (Join-Path $root "generators\route_coverage.py") $Out 2>&1 |
    Where-Object { $_ -match "^complete|ratsnest" } | Select-Object -First 1

Write-Output "assembled: $Out"