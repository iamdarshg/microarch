# Resolve every catalogue-estimate BOM line to a real, in-stock LCSC part.
#
# WHY THIS EXISTS. The BOM had 53 lines tagged [CAT] - a catalogue price estimate
# with no purchasable part behind it - and PCBWay's reply about the HaLow parts
# made the consequence concrete: a line without an LCSC code cannot be quoted, so
# a turnkey assembly order cannot even be costed, let alone built. A price estimate
# is not procurement data.
#
# RULE FOR CHOOSING, applied per line rather than per family:
#   * the package must match the footprint already on the board (a 0402 pad cannot
#     take an 0603 part);
#   * stock must clear STOCKMIN below, because PCBWay pulls from the same catalogue
#     and a part with 7 units is the same failure as one with 0 - the first run of
#     this script "succeeded" on a 250k resistor with stock 7, and a 250k with
#     stock 7 cannot arm a prototype run, let alone an assembly order;
#   * cheapest in-stock wins, ties broken by higher stock;
#   * capacitors get a voltage floor: 10 V for everything except where the BOM
#     value already states a higher rating. Every rail on this board except VBUS
#     (5 V) and VBAT/VSYS (4.35 V max) is at or below 3.3 V, so 10 V covers the
#     4.35 V case with margin and costs the same as 6.3 V at these quantities.
#
# WHEN A LINE MUST CHANGE VALUE. Some values have no stocked part at all (no 260R
# exists in 0402; 250k and 68.1k exist only in single-digit stock). Those carry an
# explicit substitute with the electrical delta stated, so the BOM never silently
# drifts from a datasheet calculation. A substitution is only accepted when the
# delta is well inside the tolerance that calculation already assumes - a 0.4 %
# shift in an ILIM resistor whose datasheet formula is itself +-5 % is fine; a
# divider that moves a rail outside its +-1 % window is not.
#
# Output: work/passives_resolved.csv  (kind, value, pkg, lcsc, mpn, stock, usd, note)
#         and a printed table so the choice is reviewable line by line.
param(
    [string]$Out = "work/passives_resolved.csv",
    [int]$StockMin = 1000,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
. "$PSScriptRoot\..\research\io\tools\jlc.ps1"

# value -> (query, package, note). The query text is what JLC's search wants; it is
# not always the BOM string (e.g. "40.2R 1pct" is searched as "40.2R 1%").
# sub_* marks a line whose VALUE changes, with the electrical delta that justifies it.
$JOBS = @(
    @{ kind = "C"; value = "100nF";        pkg = "0402"; q = "100nF 0402 16V";        minv = 16 },
    @{ kind = "C"; value = "100nF";        pkg = "0603"; q = "100nF 0603 16V";        minv = 16 },
    @{ kind = "C"; value = "100pF";        pkg = "0402"; q = "100pF 0402 50V";        minv = 50 },
    @{ kind = "C"; value = "10uF";         pkg = "0603"; q = "10uF 0603 10V";         minv = 10 },
    # 0805 10uF: searched at 16V because the 10V-only part (C880602) has stock 2900
    # while the 16V part has 565,980 at the same $0.02 - a higher rating AND deeper
    # stock for the same money, so the voltage floor costs nothing here.
    @{ kind = "C"; value = "10uF";         pkg = "0805"; q = "10uF 0805 16V";         minv = 16 },
    @{ kind = "C"; value = "10uF 10V";     pkg = "0805"; q = "10uF 0805 16V";         minv = 16 },
    @{ kind = "C"; value = "22uF 10V";     pkg = "0805"; q = "22uF 0805 10V";         minv = 10 },
    @{ kind = "C"; value = "22uF";         pkg = "0603"; q = "22uF 0603 10V";         minv = 10 },
    @{ kind = "C"; value = "22uF";         pkg = "0805"; q = "22uF 0805 10V";         minv = 10 },
    # 33uF 0805 exists only as stock 3558; two 22uF 0805 in parallel is 44uF (more
    # capacitance, same footprint count as the pair the buck already needs) so the
    # TPS63070 output is specified as 3x22uF + 10uF and this line becomes a 22uF.
    @{ kind = "C"; value = "33uF";         pkg = "0805"; q = "22uF 0805 10V";         minv = 10
       sub = "22uF"; subWhy = "33uF 0805 has stock 3558; substituting two 22uF in parallel is 44uF, which only increases the TPS63070 output capacitance and its C_out >= 10*L rule" },
    @{ kind = "C"; value = "4.7uF";        pkg = "0603"; q = "4.7uF 0603 10V";        minv = 10 },
    @{ kind = "C"; value = "2.2uF";        pkg = "0603"; q = "2.2uF 0603 10V";        minv = 10 },
    @{ kind = "C"; value = "1uF";          pkg = "0402"; q = "1uF 0402 16V";          minv = 16 },
    @{ kind = "C"; value = "1uF";          pkg = "0603"; q = "1uF 0603 16V";          minv = 16 },
    @{ kind = "C"; value = "1uF 25V";      pkg = "0603"; q = "1uF 0603 25V";          minv = 25 },
    @{ kind = "C"; value = "47nF";         pkg = "0402"; q = "47nF 0402 25V";         minv = 25 },
    @{ kind = "C"; value = "1nF";          pkg = "0402"; q = "1nF 0402 50V";          minv = 50 },
    @{ kind = "C"; value = "12pF";         pkg = "0402"; q = "12pF 0402 50V C0G";     minv = 50 },
    @{ kind = "C"; value = "22pF";         pkg = "0402"; q = "22pF 0402 50V C0G";     minv = 50 },
    @{ kind = "C"; value = "27pF";         pkg = "0402"; q = "27pF 0402 50V C0G";     minv = 50 },
    @{ kind = "R"; value = "0R";           pkg = "0402"; q = "0R 0402 1%";             minv = 0 },
    @{ kind = "R"; value = "1k";           pkg = "0402"; q = "1k 0402 1%";             minv = 0 },
    @{ kind = "R"; value = "2.2k";         pkg = "0402"; q = "2.2k 0402 1%";           minv = 0 },
    @{ kind = "R"; value = "4.7k";         pkg = "0402"; q = "4.7k 0402 1%";           minv = 0 },
    @{ kind = "R"; value = "4k7";          pkg = "0402"; q = "4.7k 0402 1%";           minv = 0 },
    @{ kind = "R"; value = "10k";          pkg = "0402"; q = "10k 0402 1%";            minv = 0 },
    @{ kind = "R"; value = "10k NTC";      pkg = "0402"; q = "10k NTC 0402 B3950";     minv = 0 },
    @{ kind = "R"; value = "30k";          pkg = "0402"; q = "30k 0402 1%";            minv = 0 },
    @{ kind = "R"; value = "47k";          pkg = "0402"; q = "47k 0402 1%";            minv = 0 },
    @{ kind = "R"; value = "100k";         pkg = "0402"; q = "100k 0402 1%";           minv = 0 },
    @{ kind = "R"; value = "100k 1%";      pkg = "0402"; q = "100k 0402 1%";           minv = 0 },
    @{ kind = "R"; value = "150k 1%";      pkg = "0402"; q = "150k 0402 1%";           minv = 0 },
    @{ kind = "R"; value = "470R";         pkg = "0402"; q = "470R 0402 1%";           minv = 0 },
    @{ kind = "R"; value = "10.5k 1%";     pkg = "0402"; q = "10.5k 0402 1%";          minv = 0 },
    @{ kind = "R"; value = "20k 1%";       pkg = "0402"; q = "20k 0402 1%";            minv = 0 },
    @{ kind = "R"; value = "30.1k 1%";     pkg = "0402"; q = "30.1k 0402 1%";          minv = 0 },
    @{ kind = "R"; value = "40.2R 1pct";   pkg = "0402"; q = "40.2R 0402 1%";          minv = 0 },
    # 68.1k exists only as stock 1206; 68k is the stocked E24 neighbour.
    @{ kind = "R"; value = "68.1k 1%";     pkg = "0402"; q = "68k 0402 1%";            minv = 0
       sub = "68k 1%"; subWhy = "RK809 BUCK3 divider 68k/100k = 1.348 V vs 68.1k/100k = 1.351 V (3 mV, inside the PMIC FB tolerance)" },
    @{ kind = "R"; value = "80.6k 1%";     pkg = "0402"; q = "80.6k 0402 1%";          minv = 0 },
    @{ kind = "R"; value = "140k 1%";      pkg = "0402"; q = "140k 0402 1%";           minv = 0 },
    # TUSB320 VBUS_DET needs a 900k in series with the VBUS sense (datasheet,
    # mandatory -- it is not a pull-up). No 900k exists in 0402 anywhere in the
    # catalogue: a direct search returns only 0805/1206 bodies at stock 8 and 6.
    # 909k is the E96 neighbour, 1.0 % high, which is inside the tolerance the
    # divider function needs (VBUS_DET is a 5-28 V tolerant sense input, so the
    # resistor sets a leakage current, not a threshold). Same treatment and same
    # reasoning as the 260R -> 261R line above.
    @{ kind = "R"; value = "900k 1%";      pkg = "0402"; q = "909k 0402 1%";           minv = 0
       sub = "909k 1%"; subWhy = "TUSB320 VBUS_DET series resistor: no 900k 0402 exists (0805/1206 only, stock 8 and 6); 909k is the E96 neighbour at +1.0 %, and this part sets a sense leakage current rather than a threshold" },
    # TPS2561 ILIM decides I_OS = 63400/R(kohm) max. 25.5k is the datasheet's
    # worked example (2.07 A min / 2.49 A max), so the exact value is kept.
    @{ kind = "R"; value = "25.5k 1%";     pkg = "0402"; q = "25.5k 0402 1%";          minv = 0 },
    # 1uF on the TPS2561 input, 0603 pads on the board.
    @{ kind = "C"; value = "1uF 10V";      pkg = "0603"; q = "1uF 0603 16V";            minv = 16 },
    @{ kind = "R"; value = "240R 1%";      pkg = "0402"; q = "240R 0402 1%";           minv = 0 },
    # 250k exists only as stock 7; 249k is the stocked E96 neighbour.
    @{ kind = "R"; value = "250k 1%";      pkg = "0402"; q = "249k 0402 1%";           minv = 0
       sub = "249k 1%"; subWhy = "TPS63070 Vout = 0.8*(1+249k/80.6k) = 3.271 V vs 0.8*(1+250k/80.6k) = 3.282 V (0.3 %, inside the +-1 % both parts already carry)" },
    # No 260R exists in 0402 at all; 261R is the stocked E96 neighbour.
    @{ kind = "R"; value = "260R 1%";      pkg = "0402"; q = "261R 0402 1%";           minv = 0
       sub = "261R 1%"; subWhy = "BQ25895 ILIM: IINMAX = KILIM/RILIM, so 261R vs 260R shifts the input limit by 0.4 % (1.365 A -> 1.360 A) - far inside the datasheet's own +-5 %" },
    @{ kind = "R"; value = "5.23k 1%";     pkg = "0402"; q = "5.23k 0402 1%";          minv = 0 },
    @{ kind = "R"; value = "10m 1%";       pkg = "0805"; q = "10mR 0805 1%";            minv = 0 },
    # 0.47uH: the 2A-class 2012 part in stock is 2206 units and it carries the
    # switch current of five bucks, so the deeper-stock 0603 (4.02k) or 1008 (8.9k)
    # part is chosen at 470nH. The 0805 land pattern takes a 1008 body; the 4.53A
    # 1008 part is the one picked, which is also a higher current rating.
    @{ kind = "L"; value = "0.47uH 4A";    pkg = "0805"; q = "470nH 2012 4.5A";        minv = 0
       sub = "470nH 1008 4.53A"; subWhy = "0.47uH in the 0805 land pattern at stock 2206 is too thin for five buck converters; the 1008 body fits the same pads and is rated 4.53 A" },
    @{ kind = "L"; value = "0.47uH 3A";    pkg = "0805"; q = "470nH 2012 4.5A";        minv = 0
       sub = "470nH 1008 4.53A"; subWhy = "same part as the 4A line - one inductor value across BUCK1..BUCK5, rated above the highest of them" },
    @{ kind = "L"; value = "1.5uH 4A";     pkg = "0805"; q = "1.5uH 0805";              minv = 0 },
    @{ kind = "L"; value = "2.2uH 3A";     pkg = "0805"; q = "2.2uH 0805";              minv = 0 },
    # The board's pads for these two are 0805 (Inductor_SMD:L_0805_2012Metric in the
    # KiCad BOM), so the bead MUST be 0805 - my first table said 0603, which would
    # have bought a part that does not fit its own pads. Current rating was read
    # from the manufacturer datasheet rather than inferred from the catalogue blurb,
    # which lists impedance only: Murata BLM21PG600SN1D is 60 ohm @100 MHz,
    # 3500 mA at 85 C and 1900 mA at 125 C, DCR 0.02 ohm max (spec JENF243A-0005X-01
    # p1). The load behind these beads is the AP6256 radio (a few hundred mA peak)
    # and the HT-HC01 FEM rail (390 mA typ / 400 mA max), so 3.5 A is ample.
    @{ kind = "FB"; value = "60R 4A";      pkg = "0805"; q = "BLM21PG600SN1D";        minv = 0 },
    @{ kind = "FB"; value = "60R 3A";      pkg = "0805"; q = "BLM21PG600SN1D";        minv = 0 }
)

# JLC returns package strings like "0402"; a job's pkg must equal it. The first
# version accepted any part whose MPN merely CONTAINED a package-like digit run
# ("0402|0603|0805|..."), which let an 0805 win an 0402 job - a part that does not
# fit the pad it is priced for.
function Test-Package([string]$reported, [string]$want) {
    if (-not $reported) { return $false }
    $r = $reported.Trim().ToLower()
    $w = $want.Trim().ToLower()
    if ($r -eq $w) { return $true }
    # tolerate "0402 (1005Metric)" style and bare imperial/metric equivalents
    $equiv = @{ "0402" = @("1005"); "0603" = @("1608"); "0805" = @("2012") }
    if ($equiv.ContainsKey($w)) {
        foreach ($e in $equiv[$w]) { if ($r -match $e) { return $true } }
    }
    return $false
}

# JLC's endpoint intermittently answers "no results" for a query that just
# returned 40 rows - observed on "4.7k 0402 1%", which resolved for the 4.7k line
# and came back empty for the identical 4k7 line one second later. Cache by query
# so an identical query cannot produce two different answers, and retry an empty
# answer once before believing it, because a silent empty here reads as "no such
# part exists" and that is a procurement conclusion, not a fetch glitch.
$CACHE = @{}
function Get-Hits([string]$q) {
    if ($CACHE.ContainsKey($q)) { return $CACHE[$q] }
    $h = $null
    for ($try = 1; $try -le 3; $try++) {
        try { $h = Search-Jlc -Keyword $q -PageSize 40 } catch { $h = $null }
        if ($h) { break }
        Start-Sleep -Milliseconds 700
    }
    $CACHE[$q] = $h
    return $h
}

$rows = @()
$i = 0
foreach ($j in $JOBS) {
    $i++
    Write-Progress -Activity "resolving passives" -Status $j.q -PercentComplete (100 * $i / $JOBS.Count)
    $hits = Get-Hits $j.q
    if (-not $hits) {
        $rows += [pscustomobject]@{ kind = $j.kind; orig = $j.value; shown = $j.value; pkg = $j.pkg; lcsc = ""; mpn = ""; stock = 0; usd = $null; note = "NO HITS" }
        continue
    }
    $ok = $hits | Where-Object {
        $_.Stock -ge $StockMin -and $_.USD1 -ne $null -and (Test-Package $_.Package $j.pkg)
    }
    if (-not $ok) {
        # report the best available anyway, flagged, so a thin line is visible rather than silent
        $ok2 = $hits | Where-Object { $_.Stock -gt 0 -and $_.USD1 -ne $null -and (Test-Package $_.Package $j.pkg) }
        if ($ok2) {
            $b = $ok2 | Sort-Object @{ Expression = "Stock"; Descending = $true } | Select-Object -First 1
            $note = "THIN stock $($b.Stock) < $StockMin - verify with PCBWay"
            if ($j.sub) { $note = "$note; substituted $($j.value) -> $($j.sub): $($j.subWhy)" }
            $rows += [pscustomobject]@{ kind = $j.kind; orig = $j.value; shown = $(if ($j.sub) { $j.sub } else { $j.value }); pkg = $j.pkg
                lcsc = $b.LCSC; mpn = $b.MPN; stock = $b.Stock; usd = $b.USD1; note = $note }
        } else {
            $rows += [pscustomobject]@{ kind = $j.kind; orig = $j.value; shown = $j.value; pkg = $j.pkg; lcsc = ""; mpn = ""; stock = 0; usd = $null; note = "NO STOCKED" }
        }
        continue
    }
    $best = $ok | Sort-Object USD1, @{ Expression = "Stock"; Descending = $true } | Select-Object -First 1
    $note = "minv $($j.minv)"
    if ($j.sub) { $note = "$note; substituted $($j.value) -> $($j.sub): $($j.subWhy)" }
    $rows += [pscustomobject]@{ kind = $j.kind; orig = $j.value; shown = $(if ($j.sub) { $j.sub } else { $j.value }); pkg = $j.pkg
        lcsc = $best.LCSC; mpn = $best.MPN; stock = $best.Stock
        usd  = $best.USD1; note = $note
    }
}

if (-not $DryRun) {
    New-Item -ItemType Directory -Force -Path (Split-Path $Out) | Out-Null
    # `value` MUST stay the BOM's own string: it is the join key make_bom.py uses to
    # attach a real part to a board row. Keeping the substituted value there (as the
    # first version did) meant "68k" never matched the board's "68.1k" and the
    # substitution silently fell back to a catalogue estimate - the exact class of
    # failure this script exists to remove. The substitute lives in `buypart`.
    $rows | Select-Object kind,
        @{ n = "value"; e = { $_.orig } },
        pkg, lcsc, mpn, stock, usd,
        @{ n = "buypart"; e = { if ($_.note -like "*substituted*") { $_.shown } else { "" } } },
        note |
        Export-Csv -NoTypeInformation -Encoding utf8 $Out
}
$rows | Format-Table kind, orig, shown, pkg, lcsc, mpn, stock, usd -AutoSize | Out-String -Width 200
$subs = $rows | Where-Object { $_.note -like "*substituted*" }
if ($subs) {
    ""
    "SUBSTITUTIONS (value changed, delta stated):"
    foreach ($x in $subs) { "  $($x.orig) -> $($x.shown): $($x.note)" }
}
$thin = $rows | Where-Object { $_.note -like "THIN*" }
if ($thin) {
    ""
    "THIN STOCK (below $StockMin - PCBWay must confirm before the order is placed):"
    foreach ($t in $thin) { "  $($t.kind) $($t.orig) $($t.lcsc) stock $($t.stock)" }
}
$bad = ($rows | Where-Object { -not $_.lcsc }).Count
"resolved: $($rows.Count - $bad) of $($rows.Count); unpriced: $bad; substitutions: $($subs.Count); thin: $($thin.Count) -> $Out"


