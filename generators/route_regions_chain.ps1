# Route every region IN SEQUENCE, each one seeing the copper already placed.
#
# WHY SEQUENCE AND ACCUMULATION, measured. Routing ten regions independently and
# merging afterwards produced 200 `shorting_items`: each region was solved against
# its own private copy of the board, so `HALOW_VBAT` crossed a `WIFI_LPO` via and
# `WIFI_VSEL` crossed the USB-C shell pad. The regions were individually correct
# and jointly wrong, which is the classic partitioning failure.
#
# So the loop is: cut region N from the RUNNING board (which already holds regions
# 1..N-1), route it, splice it back, fill, and continue. `split_regions.py`
# re-homes the running board's foreign tracks onto `XFENCE_n` nets, which keeps
# their geometry in the problem as obstacles while generating no tasks -- the same
# mechanism as the GND fence.
#
# THE MERGE IS A TEXT SPLICE, NOT A PCBNEW ADD. `merge_regions.py` and
# `merge_one.py` both die with exit 1 / STATUS_ACCESS_VIOLATION while adding
# ~90 segments + ~36 vias through the SWIG wrapper (measured three times), and
# because the old runner redirected stderr to $null it looked like a success:
# it printed `adding 91 segments` for three regions while the running board's
# MD5 stayed at its base value 28EF19C8B90AEAA765F6ECB8E6B496F4. Every merge was
# discarded and each DRC measured the base board. `splice_region.py` edits the
# s-expression directly, re-checks paren balance, and counts blocks before and
# after, so a merge either lands or fails loudly.
#
# THE RUNNING BOARD MUST BE CLEAN. Using an already-merged board as the base
# carried its 200 shorts forward and the next region reported 1764 violations,
# almost all `XFENCE_n <-> XFENCE_n` -- the fence faithfully reporting that the
# copper it was told to preserve was already shorting.
#
# RAM: one router at a time, one thread, 1150 MB ceiling. Copperline has no
# --memory flag so run_copperline.ps1 watches and kills; a killed run writes
# nothing, so the ceiling sits below the user's 1200 MB cap rather than at it.
#
# Usage:
#   .\route_regions_chain.ps1
#   .\route_regions_chain.ps1 -Order gpio,audio -Timeout 600
param(
    [string]$Base = "",
    [string[]]$Order = @("gpio", "audio", "halow", "wifi", "storage", "camera",
                         "display", "pmic", "powerin", "ddr"),
    [int]$Timeout = 700,
    [int]$CeilingMB = 1150,
    [int]$Threads = 1
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$py = "C:\Program Files\KiCad\9.0\bin\python.exe"
$drc = "C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
$dir = Join-Path $root "work\regions"
if (-not $Base) { $Base = Join-Path $root "work\chain_base.kicad_pcb" }

$running = Join-Path $root "work\chain.kicad_pcb"
Copy-Item $Base $running -Force
Copy-Item (Join-Path $root "kicad\small-board\small-board.kicad_dru") `
          ([System.IO.Path]::ChangeExtension($running, ".kicad_dru")) -Force
Copy-Item (Join-Path $root "kicad\small-board\small-board.kicad_pro") `
          ([System.IO.Path]::ChangeExtension($running, ".kicad_pro")) -Force

$baseMd5 = (Get-FileHash $running -Algorithm MD5).Hash
Write-Output "base: $Base  md5=$baseMd5"
foreach ($r in $Order) {
    Write-Output ""
    Write-Output "=== $r  $(Get-Date -Format HH:mm:ss)"
    $md5Before = (Get-FileHash $running -Algorithm MD5).Hash

    # 1. cut the region from the RUNNING board so prior copper is visible
    $env:REGION_BASE = $running
    & $py -u -X utf8 (Join-Path $root "generators\split_regions.py") $r 2>$null |
        Where-Object { $_ -match "^$r\s|^regions" }

    $board = Join-Path $dir "$r.kicad_pcb"
    if (-not (Test-Path $board)) { Write-Output "  no region file; skipped"; continue }

    # 2. the two things the router cannot infer: the board's real clearance
    #    (KiCad 9 keeps net classes in the .kicad_pro, which copperline does not
    #    read) and a config whose net names match this region's nets
    & $py -u -X utf8 (Join-Path $root "generators\inject_netclass.py") $board 2>$null |
        Out-Null
    & $py -u -X utf8 (Join-Path $root "generators\region_rules.py") $board 2>$null |
        Where-Object { $_ -match "nets kept" }

    # 3. route it
    $out = Join-Path $dir "$r`_routed.kicad_pcb"
    $rep = Join-Path $dir "$r`_routed.json"
    $cfg = Join-Path $dir "$r`_rules.json"
    Remove-Item $out, $rep -ErrorAction SilentlyContinue
    while ((Get-Process router -ErrorAction SilentlyContinue)) { Start-Sleep -Seconds 3 }
    & (Join-Path $root "generators\run_copperline.ps1") -Board $board -Out $out `
        -Report $rep -Threads $Threads -CeilingMB $CeilingMB `
        -Extra "--config $cfg --timeout $Timeout" *> (Join-Path $dir "$r`_chain.log") 2>$null
    if (-not (Test-Path $out)) {
        Write-Output "  no route output; region left unrouted"
        continue
    }

    # 4. splice it into the running board (text, not pcbnew -- see header)
    & $py -u -X utf8 (Join-Path $root "generators\splice_region.py") $r $running 2>$null |
        Where-Object { $_ -match "blocks picked|blocks before|blocks after|MISMATCH" }
    $md5After = (Get-FileHash $running -Algorithm MD5).Hash
    if ($md5After -eq $md5Before) {
        Write-Output "  MERGE DID NOT LAND (md5 unchanged) -- stopping so this is not hidden"
        break
    }

    # 5. refill so the pour is consistent for the next region
    & $py -u -X utf8 (Join-Path $root "generators\fill_zones.py") $running 2>$null |
        Where-Object { $_ -match "outlines" }

    # 6. measure: shorts first (a short invalidates the base for the next region)
    # NOTE: do NOT end this pipeline with `Select-Object -First 2`. That cmdlet
    # raises StopUpstreamCommandsException, which killed kicad-cli before it wrote
    # the report -- so the "shorts" count below read a STALE report from an earlier
    # run and printed 0 while the real report (written a moment later) held 31.
    # Capture first, then slice.
    $rpt = Join-Path $root ("work\chain_$r.rpt")
    Remove-Item $rpt -ErrorAction SilentlyContinue
    $drcOut = & $drc pcb drc --severity-all --units mm -o $rpt $running 2>&1
    ($drcOut | Select-String "Found") | Select-Object -First 2 | ForEach-Object { Write-Output "  $_" }
    if (-not (Test-Path $rpt)) {
        Write-Output "  DRC WROTE NO REPORT -- short count unknown, treating as fatal"
        break
    }
    $shorts = (Select-String -Path $rpt -Pattern '^\[shorting_items\]').Count
    Write-Output "  shorts on the running board: $shorts"
}

Write-Output ""
Write-Output "chained board: $running  md5=$((Get-FileHash $running -Algorithm MD5).Hash)"
& $py -u -X utf8 (Join-Path $root "generators\route_coverage.py") $running 2>$null |
    Where-Object { $_ -match "^complete" } | Select-Object -First 1