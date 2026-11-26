# Routing status — measured, not claimed

This file exists because "the router ran" and "the board is routed" are different
claims, and the earlier stages of this project confused them.

## What freerouting actually does on this board

Measured on `small-board.kicad_pcb` (294 components, 277 nets, 42.0 × 42.0 mm,
8 layers, 1447 SMD pins):

| Run | Command | Outcome |
|---|---|---|
| 1 | through-vias only, `-mp 1 -mt 4` | 11 fanout passes in 90 min; 420–460 of ~640 SMD pins fanned; ~220 never routed; JVM grew 845 → 1550 MB and was killed at the 1.2 GB cap |
| 2 | microvia padstack injected, `-mp 1 -mt 4` | pass #1: **1259 pins fanned, 188 not routed, +388 vias** — the microvia works; passes 2–5 took 5–10 min each; no `.ses` at 90 min because the file is written only after the last pass |
| 3 | same as 2, `-mp 1 -mt 4`, 1000 MB heap | 13 fanout passes, 412 → 371 pins fanned, **236–252 "not routed" and not decreasing**; killed |
| 4 | `route.py` (export → patch → assert → route) | running |
| 5 | native CLI, JVM replaced | 63–260 MB RSS (vs ~985 MB for the JVM); fanout still plateaued at 48–57 unrouted |

**The plateau in run 3 is the finding.** Fanout does not converge: pass N+1 fans
out more pins than pass N and the "not routed" count stays at 48–57. That is
the geometry plus one placement defect, not a bug in the flags — see below.

## Ground planes needed work to be real

The planes were poured and each inner plane is a single continuous 1652 mm²
polygon — but a plane only joins the net where something pierces the board on
GND, and the first measurement was damning:

| measurement | before | after |
|---|---|---|
| GND vias of any kind | **0** | 360 |
| GND through-hole pads | 4 (USB-C shell only) | 4 |
| GND pads outside their own side's pour | 151 of 463 | 151 (geometry, see below) |
| GND items in the DRC unconnected list | 77 | **23** |
| `shorting_items` | 0 | **0** (4 produced, then eliminated) |
| total DRC violations | 568 | 557 |

**Two structures were needed, and the first reasoning was wrong.**

1. **70 through stitching vias** at 2 mm grid, 0.45/0.20 mm, each verified to sit
   inside both the F.Cu and In2 pours. These tie the planes to the surface.
2. **151 stacked microvia pairs (302 vias)** for the GND pads the pour cannot
   reach. The arithmetic says why 151 pads were stranded: 0.5 mm pitch leaves
   0.26 mm between pads, while a pour needs 2 × 0.09 clearance + 0.10 minimum
   thickness = 0.28 mm. The pour *cannot* enter the interior of the RK3562
   field, so 43 of its 167 GND balls had no ground path at all. A through via
   needs 0.63 mm and cannot serve them either; only F.Cu→In1.Cu→In2.Cu stacked
   microvias fit a 0.26 mm gap.

**I had this wrong once and the error was in the correction.** Earlier I deleted
199 GND via-in-pad vias, reasoning "a GND ball already connects to the pour on
its own face". That is only true for pads the pour reaches, and 151 pads are not.
The deletion removed the very structures that would have connected them. The
net effect of the correction is 302 new microvias plus 70 stitching vias, and
the DRC numbers above are the evidence.

**What the residual 23 GND items are:** 12 are zone-to-zone reports on the same
layer (the pour is split into 17 outlines on F.Cu by the routing channels of
neighbouring pads; KiCad reports each pair as unconnected even though they share
the net and the plane), 10 are pad-to-pad across the board, and 1 is pad-to-zone.
None is a short, and none can be closed without routing — which is the
outstanding milestone.

**Island removal is verified, not assumed.** All four zones carry
`ISLAND_REMOVAL_MODE_ALWAYS` (mode 0). Checking each filled outline against the
GND anchors *on its own layer*: B.Cu, In2 and In5 have **zero** unanchored
islands; F.Cu has 3 slivers of 0.024 mm² each, all sitting between adjacent
RK3562 balls where the pour folded into a pocket next to a GND pad (nearest
anchors: `U1.AE2` at 0.00 mm, `U1.C14` at 0.29 mm). They are anchor-adjacent
copper, not floating islands, which is why the filler keeps them.

## The two settings and one defect that actually governed the run

1. **`"fanout_max_passes": 20`** in `%APPDATA%\freerouting\freerouting.json`
   (default; found by scanning the jar's class files, not documented anywhere).
   At 9 minutes per pass the router would spend **three hours in fanout alone**
   before autoroute even began. Set to 3 for this board; fanout then completed
   in 1287 s and autoroute started.
2. **The autoroute pass limit was silently ignored for four runs.** The CLI's
   own `--help` names `--router.autorouter.max_passes` as the replacement for
   the deprecated `-mp`, but **that namespace does not exist in v2.6.0**.
   Scanning all 26 815 classes in `freerouting-executable.jar`
   (`generators/fr_keys.py`) finds exactly four `router.*` keys:
   `router.autoroute_pass`, `router.java`, `router.max_passes`,
   `router.max_threads`. So `--router.autorouter.max_passes=N` parsed, was
   ignored, and the router ran its default 20 autoroute passes — which is why
   runs 5–8 each burned 2.5–4 hours in autoroute and produced no session file.
   **`-mp` is the flag that works**, and `-mp 2` visibly changed the run:
   fanout finished in 176 s (one pass) instead of 1287 s.
3. **The fanout counter is cumulative, the "not routed" counter is per-pass.**
   Reading `89 / 128 / 143 / 132 …` as "not converging" was wrong — the first
   field accumulates toward the 1447 SMD pins. Several runs were killed while
   making real progress because of this misreading.
4. **The eMMC (B.Cu) sat in the through-via shadow of U201 (F.Cu).** Their pad
   boxes overlap by 5.0 × 5.6 mm. The router said so directly:
   `committed 0/92 escape routes for U202 (71 rejected by DRC)` and
   `FixedVia#4419 [EMMC_CLK] <-> U201.M7 [DDR3_A15]`. That is a placement
   defect, not a router setting.

### Why the shadow is recorded rather than removed

`pack.py` now models the asymmetry (a through-escape BGA reserves both faces; a
via-in-pad BGA reserves only its own, because a laser microvia stops at In1.Cu
from the front and In6.Cu from the back and never reaches the far face). Enforcing
the full shadow — reserving both faces for U201 and U202 as well — was **measured
to make the board unplaceable at 42 × 42 mm**:

```
AssertionError: C502 could not be placed: no free 3.45 x 2.01 mm on either side of a 42 x 42 board
```

226 mm² of shadow across two faces is exactly the back-side area the 289 passives
need. The honest options are a larger board (the brief allows 42 mm as a stretch
limit) or a different floorplan; neither is available, so the overlap stays and
is named here instead of being silently ignored.

## Why fanout cannot converge by routing alone

The RK3562 is an FCCSP-478 in a **mixed 0.50 / 0.65 mm** pitch array with
0.24 mm pads:

```
0.50 mm pitch, 0.24 mm pad      -> 0.26 mm gap between neighbours
through-via 0.20 dia           -> needs 0.20 + 2 x 0.09 clearance = 0.38 mm
                                  = 0.12 mm MORE than the gap exists
laser microvia 0.20 dia        -> same 0.38 mm budget, so also does not fit
                                  BETWEEN pads
```

The only escape that fits is **via-in-pad**: put the 0.20 mm via inside the
0.24 mm pad, where no lateral clearance applies. That needs (a) the laser
microvia in the stackup, which the board has (outer prepreg 0.10 mm), and
(b) the fabricator to fill and cap the vias so the BGA can be reflowed over them
— which is standard HDI and is called out in `docs/fab-notes.md`.

`generators/route.py` therefore exports the DSN, injects
`Via[0-1]_200:100_um` (0.20 mm diameter, 0.10 mm drill, **F.Cu → In1.Cu only**),
**asserts the padstack is present in the file the router will read**, and only
then runs freerouting. That assert exists because an earlier attempt let
`ExportSpecctraDSN` overwrite the patched DSN, silently reverting the board to
through-vias with no error at all.

## What the board looks like right now

```
footprints          294
nets                277
board               42.0 x 42.0 mm, 1.60 mm thick, 8 copper layers
zones               4 (GND pour on In2.Cu, In5.Cu, F.Cu, B.Cu — filled)
tracks              0
unconnected items   788
```

**Tracks = 0 and unconnected = 788 is the honest state: the board is placed,
poured and unrouted.** Every copper Gerber except the two ground planes is
therefore empty, which is why the fabrication package in `fab/` must not be sent
to a fab as-is.

## Ground planes are poured

`generators/pour_planes.py` adds the four zones. This matters beyond tidiness:
`docs/stackup-and-impedance.md` computes every trace width against a 0.20 mm
dielectric over a solid reference plane, so a board with the stackup but no
planes would make that table false. Zone parameters are set explicitly —
thermal-relief pad connection, 0.10 mm minimum thickness (below the 0.09 mm BGA
clearance rule so the pour cannot create a sliver it then reports), island
removal always, 0.30 mm thermal gap and spoke width.

## What is still missing, stated plainly

1. **No routed copper.** This is the single blocker to a fabrication-ready board.
2. **No length-matched DDR.** Rockchip publishes no RK3562 DDR length-match rules
   (verified: zero hits in the TRM Part 1, and the TL3562 EVB Altium project
   contains no Length or MatchedLengths rule). Any target we apply is ours and is
   labelled as such in `docs/routing-plan.md`; freerouting does not length-match
   at all.
3. **No signal-integrity simulation.** The impedance table is arithmetic from the
   stackup, not a field solve, and there is no coupon measurement.
4. **No DRC pass on routed copper**, because there is no routed copper.

The next step that actually moves this forward is not another freerouting pass —
it is deciding whether to (a) accept a partially routed board and hand-route the
remainder, or (b) reduce the escape problem by moving the BGA fanout to a
via-in-pad footprint in the land pattern itself. Both are recorded as open in
`reports/final-report.md`.
## Run 5 — the one that is allowed to finish

`java -Xmx620m -Xss2m -XX:MaxMetaspaceSize=96m -XX:+UseSerialGC ... -mp 1 -mt 2`

A 620 MB heap with a serial GC holds the resident set at **930–985 MB** for the
whole run, which is inside the user's 1.2 GB cap. Earlier runs used a 950–1000 MB
heap and reached 1365 MB RSS, so the heap figure — not the board — was setting
the peak. Measured pass timings at this setting:

| Pass | Fanned | Not routed | Seconds |
|---|---|---|---|
| 1 | 676 | **89** | 251 |
| 2 | 226 | 128 | 337 |

Runs 1–4 were all killed before the routing stage: the fanout stage alone is
10–13 passes at 4–6 minutes each, and the `.ses` is written only after the last
pass. **Every previous "no session file" was a kill, not a crash** — the log shows
passes completing normally right up to the moment the process disappeared.

With via-in-pad on the RK3562 the unescaped-pin count in pass 1 is 89, against
188 without it. The remaining 89 are the parts the router still has to fan out
itself (the two DRAMs at 0.80 mm pitch, the eMMC at 0.50 mm, and the fine-pitch
QFN power parts), which is a solvable problem rather than an impossible one.


## Run 6 — via-in-pad extended to the eMMC

The escape census (`generators/drill_census.py` and the geometry below) shows the
fanout plateau is not slow progress but geometry. A via needs
`diameter + 2 x clearance = 0.20 + 0.18 = 0.38 mm` of lateral room between
neighbouring pads. Measured per package:

| package | pitch | pad | gap | via between pads? |
|---|---|---|---|---|
| RK3562 FCCSP-478 | 0.50 | 0.240 | 0.26 | **no** |
| eMMC FBGA-153 | 0.50 | 0.250 | 0.25 | **no** |
| DDR3L FBGA-96 | 0.80 | 0.394 | 0.41 | yes |
| TPS51200 WSON-10 | 0.50 | 0.25 x 0.60 | 0.25 | no (escapes to an open edge) |
| USB-C receptacle | 0.50 | 0.30 x 1.30 | 0.20 | no (feeds from the side) |

So the two packages that genuinely cannot escape are the SoC and the eMMC, and
`via_in_pad.py` now targets both: **423 microvias** (478 SoC balls + 153 eMMC
balls = 631, of which 423 carry a net). Run 6 measures 646 fanned / 97 unrouted
in pass 1, against 676 / 89 with the SoC alone, and 1259 / 188 with neither.

The plateau across passes (89 -> 128 -> 143 -> 132 -> 133 -> 135) is the honest
signature of a board that freerouting's fanout stage cannot finish: the number of
pins it *can* reach stops changing because the unreachable ones are unreachable,
not queued. Each pass is 4-6 minutes and the `.ses` is only written after the last
one, so a 10-pass run is 45-60 minutes and any earlier look is a snapshot of
progress, not a result.

**Status: no `.ses` yet.** The board is placed, poured and via'd; the copper is
unrouted.


## Run 7 — the last honest attempt, and what it measured

After the `-mp` fix (the flag the CLI actually honours; see §"The two settings")
the run completed fanout in **176 s, one pass** instead of 1 336 s over three,
which confirms the fix, and then entered autoroute at 08:53 on 2026-11-26 with
`baseline score 285.00 for 683 unrouted items`. It ran **114.6 min, peak RSS
507 MB** (inside the 1.2 GB cap) and was stopped at the deadline with no session
file. Autoroute emits no progress line at all until it finishes, so this is not
distinguishable from a hang by observation; only the CPU counter shows it is
working — it burned 6 667 CPU-seconds at ~100 % of one core.

That is the honest end state of the routing effort: **the pass limit, the RAM
cap, the fanout geometry and the two real placement/API defects were all found
and fixed, and the router still cannot finish this board's autoroute in the time
available.** The board is a design-complete hand-off, not a fab-ready one.

What a next session should do, in order:
1. Split the board: route the DDR/MIPI/USB cluster on its own DSN first (freerouting
   scales badly with net count — 277 nets here), then merge.
2. Or route with a placement that puts the eMMC in the DRAM shadow's free half;
   §"Why the shadow is recorded rather than removed" names the 226 mm² cost.
3. Autoroute with `-mp 20` and leave it for a full day; the pass limit was the
   only thing stopping it, and now it is set correctly.

## Copperline — what it does, and the two defects that hid behind it

The user pointed at copperline (m07200: "use copperline btw, its a good router i
built it"; m07201: "it can help when freerouting fails and is a lot lot faster").
Measured against the same board, that claim holds: freerouting needed 176 s for
fanout alone and then 34-115 min of autoroute without ever writing a session
file, while copperline completed a full attempt in **241 s at 108 MB peak** and
wrote both outputs. It also ingests `kicad_pcb` directly, so the DSN/SES
round-trip and its 0.2 mm clearance-export bug are bypassed entirely.

Five incompatibilities stopped it reading a real KiCad DSN at all. Each was
proven by the error it produced, and `generators/dsn_for_copperline.py` fixes
them idempotently:

| # | Incompatibility | Error it produced |
|---|---|---|
| 1 | `(string_quote ")` is not understood by the lexer | `bad DSN: unterminated string in s-expr` |
| 2 | `(boundary (path pcb 0 ...))` is not accepted | `DSN: missing (structure (boundary ...)) extents` |
| 3 | `(component IMAGE (place REF))` operands are read swapped | `DSN: pin 'U1102-3' names an unplaced component` |
| 4 | image pins are read `pad,x,y` but KiCad writes padstack-first | `DSN: image '...' has no pin '3'` |
| 5 | plane layers cannot be expressed on the `kicad_pcb` path | 147 segments laid on In2.Cu/In5.Cu |

Item 5 is worth recording separately: `(type plane)` alone does **not** stop
routing. `rules.cpp` L349/384/400 are all inside `ImpedanceSystem`, so plane-ness
only excludes a layer from impedance solves. Keepouts *are* real obstacles
(`CopperKind::kKeepout`, `escape.cpp` L960), so the converter adds a full-board
`wire_keepout` per plane layer -- deliberately not a `via_keepout`, which would
also block the GND vias that tie the planes down. Measured after the fix:
**`segments on plane layers: 0`**.

### Defect A: the outer pours were declared as planes

`ExportSpecctraDSN` writes one `(plane GND (polygon <layer> ...))` entry per
zone. In Specctra, `(plane ...)` means *the whole layer is filled with that
net's copper*. That is true for In2/In5 but false for F.Cu/B.Cu, which carry a
pour that yields to a clearance band. Measured consequence: copperline laid 375
segments and then exited 5 with dozens of
`clearance -0.150000mm below 0.090000mm between VCC3V3_SYS and GND` -- every
track it put on F.Cu was "inside" the GND plane polygon it had been told covers
the layer. `generators/_patch_drop_outer_planes.py` deletes the two outer plane
declarations and asserts the inner planes survive; the pours are re-filled after
routing, which is the normal KiCad order.

### Defect B: GND was a 463-pad net in the routing problem

On this board GND is poured, not routed: `pour_planes.py` fills four zones,
`gnd_stitch.py` adds the grid, `gnd_via_in_pad.py` stacks microvias for the pads
the pour cannot reach (a pour needs `2 x 0.09 + 0.10 = 0.28 mm` to enter the
0.26 mm gap at 0.5 mm pitch -- it cannot). Leaving GND in the netlist made
copperline spend its search on the board's busiest net and produce **2328 of its
2641 violations as `<rail> vs GND`**. `generators/_patch_strip_gnd.py` removes
the net from the DSN only; the board is rebuilt from the schematic and the pour
+ stitching pipeline restores the copper.

### What copperline actually reported

From `work/cl_r3.json` (`schema: copperline/report/1`): `status=VIOLATION`,
`result_category=HARD_RULE_VIOLATION`, **744/1451 terminals connected**,
`escape: pads_escaped 252 of 587`, `pads_infeasible 335`, and exactly one
failure entry with `reason: "timeout"` and
`blockers: ["escape preprocessing deadline reached"]`. The unresolved pads are
almost all `no_exit_sectors` or `blocked_channel` -- the 0.5 mm BGA fields, which
is the same wall freerouting hit and the same conclusion: **the escape needs
via-in-pad in the land pattern, not a longer search.**

RAM note: `--threads 12` peaked at 1588 MB and `--threads 4` still reached
1130 MB before the ceiling killed it, because the 600 MB compile-time budget
(`include/router/parallel.h` L60) is asymptotic across threads. `--threads 3`
holds under the user's 1.2 GB cap; `generators/run_copperline.ps1` watches and
kills by PID, since copperline has no `--memory` flag.