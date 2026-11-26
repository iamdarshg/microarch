param(
    [int]$MaxAtOnce = 3,
    [int]$Timeout = 300,
    [switch]$Wait,
    [switch]$Status
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$regions = @("storage", "camera", "display", "wifi", "pmic", "powerin", "ddr", "gpio", "audio", "halow")
$dir = Join-Path $root "work\regions"
$exe = "D:\CodeProjects\router\build\router.exe"
$runner = Join-Path $root "generators\run_copperline.ps1"

function Show-Status {
    foreach ($r in $regions) {
        $out = Join-Path $dir "$r`_routed.kicad_pcb"
        $rep = Join-Path $dir "$r`_routed.json"
        $done = (Test-Path $out) -and (Test-Path $rep)
        $live = Get-Process router -ErrorAction SilentlyContinue | Where-Object {
            $_.CommandLine -like "*$r.kicad_pcb*" }
        $state = if ($done) { "done" } elseif ($live) { "running" } else { "pending" }
        $kb = if ($done) { [int]((Get-Item $rep).Length / 1024) } else { 0 }
        "{0,-8} {1,-8} {2}" -f $r, $state, $(if ($done) { "$kb KB report" } else { "" })
    }
}

if ($Status) { Show-Status; exit 0 }

# launch with a simple concurrency gate
$started = @()
foreach ($r in $regions) {
    $board = Join-Path $dir "$r.kicad_pcb"
    $out = Join-Path $dir "$r`_routed.kicad_pcb"
    $rep = Join-Path $dir "$r`_routed.json"
    $cfg = Join-Path $dir "$r`_rules.json"
    if (-not (Test-Path $board)) { Write-Output "skip $r (no region file)"; continue }
    if (-not (Test-Path $cfg)) { Write-Output "skip $r (no rules)"; continue }
    if ((Test-Path $out) -and (Test-Path $rep)) { Write-Output "skip $r (already routed)"; continue }

    while ((Get-Process router -ErrorAction SilentlyContinue).Count -ge $MaxAtOnce) {
        Start-Sleep -Seconds 5
    }
    $log = Join-Path $dir "$r`_run.log"
    $args = @("-NoProfile", "-Command",
        "& '$runner' -Board '$board' -Out '$out' -Report '$rep' -Threads 2 " +
        "-CeilingMB 950 -Extra '--config $cfg --timeout $Timeout' *> '$log'")
    $p = Start-Process -FilePath "pwsh" -ArgumentList $args -WindowStyle Hidden -PassThru
    $started += [pscustomobject]@{ region = $r; pid = $p.Id; log = $log }
    Write-Output ("launched {0,-8} pid {1}" -f $r, $p.Id)
}

if ($Wait) {
    do {
        Start-Sleep -Seconds 20
        $live = Get-Process router -ErrorAction SilentlyContinue |
                Where-Object { $_.CommandLine -like "*.kicad_pcb*" }
        $n = if ($live) { @($live).Count } else { 0 }
        Write-Output "  $n router process(es) still running"
    } while ($n -gt 0)
}

Write-Output ""
Write-Output "started: $($started.Count)"
if (-not $Wait) { Write-Output "not waiting -- re-run with -Status to read results" }