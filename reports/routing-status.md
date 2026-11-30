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

## Getting copperline's copper onto the real board

The router's exported `kicad_pcb` is a routing *result*, not a board: it contains
**988 pads instead of the design's 1734**, because its exporter drops every
pad with no net. Adopting that file would delete all 463 GND pads. So
`generators/merge_tracks.py` copies only tracks and vias onto the project board
and matches nets **by name** (net ids are per-file and meaningless across files).
It refuses to run if the target already has copper, so a second merge cannot
double it, and it re-reads the saved file so the printed counts describe what the
fab will see.

Two routing problems were tried, because whether GND is in the netlist changes
the result:

| route problem | copper merged | DRC violations | shorts | clearance | unconnected |
|---|---|---|---|---|---|
| GND stripped (`cl_cl_nognd.dsn`) | 495 seg + 118 via | 1511 | 199 | 291 | 499 |
| GND present, GND copper dropped at merge (`cl_cl2.dsn`) | 203 seg + 50 via | **883** | **97** | **86** | 499 |

GND-present wins on every axis, and the reason is visible in the short list: with
GND stripped, copperline routed a board where the GND pads did not exist, so its
tracks have clearance to nothing where a GND pad now sits (`Track [CHG_TS] on
F.Cu @(13.41, 0.96)` against `Micro Via [GND]`). With GND present, its pads act
as obstacles and the surviving shorts are ordinary track-to-track spacing
violations: `CSI_D1P`/`VCC_DDR`, `VTT`/`VCC_DDR`, `SDIO_PWREN`/`GND`.

**883 violations still means the board is not manufacturable.** The merge is the
right mechanism; the input is still not a complete route.

## The measured wall: no via fits the RK3562 field

`generators/escape_census.py` computes, per package, the smallest
rectangle-to-rectangle gap between any two pads and compares it with what a via
needs at the board's 0.09 mm rule (`diameter + 2 x clearance = 0.38 mm`):

| package | pads | min gap | verdict |
|---|---|---|---|
| **RK3562** | 478 | **0.260** | no room for a via (need 0.38) |
| eMMC KLM8G1GETF | 153 | 0.250 | no room for a via |
| RK809-5 | 69 | 0.200 | no room for a via |
| AP6256 | 47 | 0.290 | no room for a via |
| HT-HC01-V2 | 38 | 0.250 | no room for a via |
| **MT41K512M16 (DDR)** | 96 | **0.406** | via between pads OK |
| usblc6 | 6 | 0.418 | via between pads OK |

The arithmetic at 0.5 mm pitch: 0.50 - 0.24 = 0.26 mm of gap; a through via needs
0.20 + 2 x 0.09 = 0.38 mm. **It does not fit, and no amount of search time changes
that.** The DDR at 0.80 mm pitch does fit, which is why DDR escapes were never the
blocker. The two ways out are via-in-pad (a via inside the ball, no lateral
clearance, which the board already does for GND) or a finer via class that the
router can place as a microvia.

Copperline cannot take the second route, and this is now confirmed from its
source rather than inferred: `src/dsn.cpp` L520-522 states *"Micro-via /
blind-buried spans are out of scope: record honestly"*, and the import warning on
every run lists only `via geometries available: Via[0-7]_600:300_um` -- the DSN's
`Via[0-1]_200:100_um` microvia is read and discarded. So the router is forced to
attempt a 0.6 mm through via in a 0.26 mm gap, and reports
`pads_infeasible 335` / `no_exit_sectors`. That is a capability boundary, not a
tuning problem.

### A checker bug found while proving this

The census first printed `PADS OVERLAP -- pattern defect (should never happen)`
for AP6256, CW2015 and MAX98357A. A footprint whose DRC is clean cannot have
touching pads, so the checker was wrong: `PAD_RE` captured the pad's rotation but
threw it away, building a 1.500 mm-wide box for AP6256 pads 12/13 which are
`(at -4.50 5.89 90.00) (size 1.500 0.600)`. Rotated, they occupy 0.600 in x, so
their real gap is 0.89 - 0.60 = 0.29 mm. Fixed; all four false "overlap" verdicts
disappeared and no verdict in the table above depends on the broken version.
## Getting to zero shorts, and what it cost

The first merge of copperline's copper onto the real board produced **199
shorts**. They were not a placement accident or a merge bug: they are what
happens when a router that cannot see a pour is asked to route a board whose
ground is a pour. copperline says so itself, in `work/cl_g90b.json`:

```
verification.violations: 3097   (every one of them)
{"type": "clearance", "rule": "board_default",
 "detail": "clearance 0.000000mm below 0.090000mm between GND and
            /04 Power in .../FG_CELL", "net_a": 0, "net_b": 140}
```

`net_a` is 0 -- GND -- in all 3097. There is no Specctra construct for "this
layer carries a pour that yields by 0.09 mm", and declaring the outer pours as
`(plane GND (polygon F.Cu ...))` was worse in the other direction: every track
then counted as inside the plane, producing dozens of false violations and exit
5. Both settings were tried and both were measured; the third one does not
exist.

So the resolution is the one a human uses on the same board: **keep the copper
that is legal, delete the copper that shorts, re-pour around what remains**, with
KiCad's own DRC as the judge rather than arithmetic. `generators/prune_shorts.py`
does that in a loop, and its header states the deletion rules and the reason for
each:

| rule | why |
|---|---|
| a non-GND track that shorts | router output; it could not see the pour |
| a **GND track** that shorts | GND is poured on four layers and tied by stitching vias, so a GND segment adds almost nothing and creates a new way to short |
| a **GND via** that shorts | the signal copper is what the board is for; the GND structure is rebuilt by `gnd_stitch.py` / `gnd_via_in_pad.py` |
| a non-GND via that shorts | kept -- a router via is a legal decision, and its GND partner is deleted by the rule above |

Result: **199 shorts -> 0** in seven passes, DRC **1511 -> 765**. The cost is
real and is not hidden: **428 -> 273 segments**. Those 155 deleted segments are
copper the board lost, which is why the routing coverage number moved rather than
improved:

```
route_coverage.py:  nets with 2+ pads 275
                    complete 0   partial 1 (GND 420/463)   untouched 274
                    ratsnest links open 817
```

### Two of my own guards were the cause of 47 of those shorts

Both were correct on the board they were written for -- a board with no tracks --
and silently wrong the moment copper existed:

- `gnd_stitch.py` avoided pads and vias but **not routed tracks**, so the 2 mm
  stitching grid dropped GND vias onto signal traces. DRC named it:
  `[shorting_items]: nets CHG_TS and GND @(13.41, 0.96): Track [CHG_TS] on F.Cu`
  against `@(10.20, 1.02): Micro Via [GND]`. Fixed with `track_segments()` +
  `seg_dist()`; a through via is a hole on every layer, so signal copper on any
  layer is an obstacle.
- `gnd_via_in_pad.py` avoided drilled holes but **not routed vias**, so a stacked
  GND microvia landed 0.17 mm from a router via:
  `nets WIFI_REG_ON and GND @(7.14, 8.22): Via [WIFI_REG_ON] on F.Cu - B.Cu`
  against `@(6.97, 8.47): Micro Via [GND]`. Fixed by collecting `via_pts` with
  `GetDrillValue()` (never `GetWidth()` -- see below) and rejecting candidates
  within `VIA_R + drill_r + 0.09`.

Measured effect of the two fixes: `gnd_stitch` 70 -> 58 vias added, 12 rejected
next to signal tracks; `gnd_via_in_pad` 193 -> 146 pairs, 46 rejected next to
routed copper. Both docstrings quote the DRC text, so the guard cannot be
quietly removed later.

### GND was held to a rail's clearance, which was simply the wrong rule

After the shorts were gone, 133 `[clearance]` violations remained and every one
read:

```
Clearance violation (netclass 'Power' clearance 0.1500 mm; actual 0.1023 mm)
```

The cause was `rules.class_of()`: GND matched `POWER_PREFIX` and inherited the
Power class. But GND on this board is a **pour on four layers**, not a routed
rail -- its current does not travel in a 0.30 mm trace, it travels in the plane.
The 0.15 mm figure exists for current-carrying copper and does not belong on a
pour net. GND now maps to `Default` (0.09 mm): **clearance 133 -> 112**, DRC
765 -> 760, with zero new violations of any other class. The change is applied to
the existing board by `generators/apply_rules.py`, because a rebuild would delete
the copper; `net.SetNetClass()` is not usable through SWIG
(`TypeError: ... argument 2 of type 'std::shared_ptr<NETCLASS>'`), so it uses
`ns.SetNetclassPatternAssignment()`, the same call `pcb_api.py` makes at build
time.

## The GND fence: making ground an obstacle without making it a task

Route regions with GND stripped and the copper is fast and complete (gpio 8/8
nets, 33/33 tasks, 0 unconnected, 18 s, 98 MB) but visibly wrong: the router
cannot see the 463 GND pads, so it draws straight across them and every merge
attempt starts at 199-201 `shorting_items`. Keep GND with its net and the router
treats all 463 pads as terminals to join -- gpio went from 33 tasks to 264, every
one reporting `failed: net GND (timeout)`, and connected 32 of 534 terminals in
423 s. Giving GND a plane on In2/In5 changed nothing: the plane removes
pad-to-pad routing but not the accessibility tasks, so it was still 264 tasks and
the same timeouts.

The third option is the one that works: **give every GND pad its own single-pad
net** (`GFENCE_1`, `GFENCE_2`, ...). A net with exactly one pad has no second
terminal, so the router creates no task for it; the copper is still real, so
clearance is still enforced and its tracks cannot cross it. `src/kicad.cpp` L321
in copperline drops pads with `!has_net || net == 0`, which is precisely why the
no-net variant was invisible -- a genuine net id is required for the pad to exist
in the routing problem at all.

Measured on the gpio region, same 300 s budget, before vs after:

| GND handling | terminals | tasks | status |
|---|---|---|---|
| stripped to no-net | not reported (invisible) | 33 | 8/8 nets, 0 unconnected, 18 s |
| routed as net GND | 32/534 | 264 | all `net GND (timeout)`, 423 s |
| plane on In2/In5 | 32/534 | 264 | same timeouts, 423 s |
| **fenced, one net per pad** | **198/223** | **31** | timeouts only on the analog rails |

`split_regions.py` implements it and reports the count as
`pads_gnd_fenced` in each region manifest (gpio: 180 fenced, 250 unassigned).
`REGION_GND=keep` restores the routed-GND variant, `REGION_GND=off` the no-net one,
so the comparison stays reproducible rather than remembered.

The remaining gpio failures are all analog supply rails (`VCCA_0V9_USB`,
`VCCA_1V8`, `VDDA_0V9`, `MIPI_CSI_0V9`, `MIPI_DSI_AVDD_0V9/1V8`) -- they are
wide, they span the region, and each needs a real path rather than a stub, so they
run out of time before the small digital nets. That is a budget problem, not a
modelling one, which is why the re-run uses 900 s.

### Region results after the netclass injection

KiCad 9 stores net classes in the `.kicad_pro` file, not the board, so
`small-board.kicad_pcb` contains zero `(net_class ...)` blocks. Copperline's
`src/kicad.cpp::parse_net_classes()` takes the board-wide clearance from that
block and there is no config key that overrides it -- `RuleResolver::from_config`
reads `width_classes`, `ampacity`, `impedance`, `voltage_table`, `class_pairs`,
`pair_rules` and `via_classes`, but the fallback is
`board.defaults.clearance_nm`, which only the net_class block sets. So every run
before this was routed to a compiled-in **0.15 mm** default (`include/router/rules.h`
L418) while the board's real Default class is 0.09 mm, and every region exited 5
on clearance violations that do not exist.

`generators/inject_netclass.py` writes a `(net_class "Default" ...)` block into the
region file, translating the project file into the form the parser reads. No
geometry and no rule changes: 0.09 mm is exactly what `generators/rules.py` writes
into the project file. Verified by `analyze --json` reporting
`net.required_width_mm = 0.09` and `width_source = board_default` afterwards.

Measured effect on the two regions that have been through both pipelines:

| region | before injection | after injection |
|---|---|---|
| gpio | 202/223 terminals, 14/31 tasks | **222/223 terminals, 30/31 tasks** |
| audio | 199/199 terminals but 4 clearance violations at 0.15 mm | **199/199 terminals**, violations all at 0.09 mm |
| wifi | 8/27 nets, 34 unconnected | **268/303 terminals (88%)** |

The residual violations in every region are `GFENCE_n` pairs -- two fenced GND pads
whose own edges are 0.09 mm apart, which the injected class now permits and the
fence geometry occasionally does not meet, because a fence pad inherits the
rectangle of the pad plus its mask. They are pads, not router copper, and they
disappear when the fence is removed at merge time.

## Foreign pads were invisible, and that is what made every merge short

The GND fence fixed GND. It did not fix the rest of the board, and the gpio
merge is what proved it: the first `shorting_items` on the merged board was

```
[shorting_items]: Items shorting two nets (nets CSI_D0N and MIPI_CSI_0V9)
    @(4.9700 mm, 20.4700 mm): Pad AG9 [CSI_D0N] of U1 on F.Cu
    @(5.0350 mm, 20.3850 mm): Via [MIPI_CSI_0V9] on F.Cu - B.Cu
```

A via for one of the region's own rails, placed on top of a foreign SoC ball.
The cause is the same importer rule that made GND fail: copperline drops pads
with `!has_net || net == 0` (`src/kicad.cpp` L321). `split_regions.py` had been
clearing every non-owned pad to net code 0, so **500 foreign pads in the gpio
region were invisible** -- not obstacles, just absent. A router cannot avoid
what it cannot see.

Measured on the region file before the fix: `segments 846, vias 383, GFENCE net
decls 360, all net decls 874` -- and 500 pads with no net. After the fix
(`PFENCE_n` fencing, one single-pad net per foreign pad): `GFENCE decls 360,
PFENCE decls 500, no-net pads 0`.

| gpio region, same 300 s budget | terminals | tasks | vias | length |
|---|---|---|---|---|
| foreign pads cleared to no-net | 210/223 | 21/31 | 46 | 614.2 mm |
| foreign pads fenced as `PFENCE_n` | **770/773 nets, 27/32 tasks** | | 71 | 714.9 mm |

The fence is the general form of the GND fix: a single-pad net is real copper
that must be cleared around, with no second terminal, so it creates no routing
task. GND gets `GFENCE_n`; everything else gets `PFENCE_n`.

## Chaining regions cannot converge, and the reason is measurable

The plan was to route each region on the board produced by the previous one, so
prior copper is an obstacle. That does not work, and the failed merge says why:

```
[shorting_items]: Items shorting two nets (nets VCCA_1V8 and /07 .../HALOW_JTAG_TDI)
    @(12.3850 mm, 15.0850 mm): Via [VCCA_1V8] on F.Cu - B.Cu
    @(12.6200 mm, 13.1200 mm): Track [/07 802.11ah HaLow - H...
```

copperline imports pre-routed copper (it reports `prerouted_traces` and
`prerouted_vias` and re-homes them onto single-endpoint `XFENCE` nets so they
create no tasks) but it does **not** treat that copper as a clearance obstacle.
Every chained region therefore lays its own fresh copper with clearance to
nothing where the previous region's copper sits, so chaining accumulates shorts
faster than it accumulates connectivity.

Verified end-to-end: three regions spliced onto a clean base and pruned to zero
shorts give **complete 31, partial 155, untouched 89, ratsnest 917** against the
clean base board's **complete 25, partial 157, untouched 93, ratsnest 882**. The
merge is worth +6 complete nets and -15 open links *after* paying the prune cost,
which is a real but small return for a whole routing run per region.

The alternative -- route the whole board as one problem, with GND fenced -- is
the only path with no merge step and therefore no cross-region collisions. It
was attempted with `generators/fence_board_gnd.py` (463 GND pads fenced, netclass
injected, `work/whole_rules.json` with 16 nets) and ran 2011 CPU-seconds without
writing output, so it has not converged either. It remains the most promising
single-problem formulation and is the first thing to retry with a longer budget
and a single thread.

## Final repair pass (2026-11-27 07:47)

Four defects remained after the region merge and were fixed in this order. Each
one is the kind that survives every summary count.

1. **34 offset vias** for rail pads that cannot take a centre via. A 0402 bypass
   pad is 1.4 mm and its neighbours are ~1 mm away, so even a 0.30 mm via is
   refused by `pour_one.py`'s size ladder. `rail_via_offset.py` places a SMALL
   0.35/0.15 via 0.55-0.85 mm out at 30-degree steps and joins it with a 0.20 mm
   stub, checking the *whole stub* against every foreign pad rectangle
   (`seg_rect_dist`, not point sampling - the first version sampled endpoints
   only and shorted 32 times). Added 34, refused 161.
2. **424 duplicate track segments** removed. They were exact duplicates - same
   net, layer, width and endpoint pair - created by the region merge adding the
   same copper twice. Removing them changed connectivity by nothing (complete
   stayed 40, links stayed 782) while cutting the copper object count 24 %, which
   is the proof they were redundant rather than load-bearing.
3. **Three zero-ring mechanical holes retired** (`U1102` RF shield at 0.5/0.5,
   `J401` shell at 0.6/0.6 twice) - a PTH pad whose pad size equals its drill has
   no annulus at all. Set to NPTH, which is what they physically are.
4. **Four thin thermal pads enlarged** on `U203` (TPS51200) from 0.30 to 0.45 mm
   against a 0.20 mm drill: a 0.05 mm ring is a laser-via dimension, not a
   through-hole one.
5. **One crossing track removed** - a `DDR3_A2` segment lay across the `VBAT`
   trunk at (37.85, 24.79). It was routed by the DDR region against a copy that
   did not contain the power region's copper.

Measured outcome: DRC 1013 -> **985**, FAB bucket 181 -> **154**,
`shorting_items` 0, `tracks_crossing` 0, `annular_width` 0, `via_diameter` 0.
Segments 873, vias 946 (350 laser microvia + 596 through), track length
1181.7 mm, 23 zones, 0 segments on any plane layer, 40 nets complete of 275,
782 open ratsnest links.

## Two defects I had already "fixed" came back, and one verdict of mine was wrong

**`pour_one.py` re-broke WIFI_VBAT with the same mistake I had documented
elsewhere.** Pouring `WIFI_VBAT` onto In1 to reach its 7 pads dropped a via at
(6.175, 32.580) straight onto `SDIO_D1` and shorted the pair. The guard stored
each foreign track's two ENDPOINTS as obstacles, so a 5.2 mm track passing under
a pad centre was invisible. This is the identical point-sampling error that had
already cost 32 shorts in `rail_via_offset.py`, where the fix was written up and
not carried across. Both files now measure point-to-SEGMENT distance; the
duplication is deliberate because the two scripts must agree.

The restructure that followed also broke `main()`: the replacement text defined
`seg_dist` in the middle of the function body, so everything after it became
unreachable, the script printed `poured` and silently never saved. Caught by
noticing that the run printed no `vias added` line at all - **a step that prints
half its expected output did not finish.**

**A "freerouting artefact" I dismissed was a real 0.035 mm clearance defect.**
For weeks the board carried

    [clearance]: netclass 'Power' clearance 0.0890 mm; actual 0.0351 mm
    @(33.46, 16.14): Pad 1 [VDD_LOGIC] of C110 on F.Cu
    @(34.0001, 16.03): PTH pad [GND] of U203

and I had written it off because C110 is on F.Cu and U203 is on B.Cu. **U203's
pad is a PLATED THROUGH HOLE**, so it exists on every layer and the gap is real.
Moving C110 by -0.15 mm in x cleared it; +0.15 mm made it a short. `FAB 32 -> 31`,
links unchanged, 0 shorts.

**The one FAB item left is artwork, not copper.** `[solder_mask_bridge]` between
`U1102`'s NPTH acoustic port and `U404` pad 9 on B.Mask. Four attempts, all
measured, none improved it: removing mask layers through the API (reported
success, file still spelled `*.Mask` - a silent no-op), moving the microphone in
three directions (each created real copper shorts elsewhere, because it sits in
the corner the USB-C and FPC connectors already crowd), and shrinking the pad's
mask margin to -0.06/-0.15/-0.25 mm (count stayed 1, so the aperture is driven by
the NPTH drill, not the pad margin). The NPTH aperture was removed at TEXT level
and verified gone from the file (`npth pads with a mask aperture: 3, rewritten:
3` -> `after write: 0`), which is a real artwork change, and the remaining report
entry persists independently of it. It is a solder-mask sliver a fab will either
accept or ask about; it is not a short and exposes no copper.

Measured state after all four passes: **868 segments + 707 vias (352 laser + 355
through), 24 zones, 1146.7 mm of track, 0 plane segments, 0 shorts, DRC 601
(FAB 31 / ROUTING 824 / COSMETIC 244), 40 nets complete / 165 partial / 70
untouched, 753 open links, 938 of 1464 netted pads connected (64.1 %)**, 727
drill hits of which 509 are 0.100 mm laser.


## The longer DDR run was better in the router and worse on the board

Re-running the DDR region with a 900 s budget instead of 300 s made a real
improvement in isolation: **357/545 terminals connected (was 321), 237 nets
routed (was 232), 123 vias (was 90), 912.5 mm**. Splicing it onto the live board
produced **199 shorts** -- the usual shape, router copper landing where another
region's copper or a GND pad now sits -- and after the prune loop took those to
zero the board measured **complete 38 / 782 links / FAB 112**, i.e. **two fewer
complete nets and 30 more open links than before the splice**. Reverted.

That is the clearest measurement yet of why chaining regions this way loses:
the router's own metric improves while the merged board degrades, because each
region is solved against a picture of the board that the merge invalidates.
A region result is not additive; it has to be judged after the merge, and the
merge has to be judged after the prune.

Also measured this pass: giving the three occupied inner rails (VCC_DDR on In3,
VCC_3V3 on In4, VCC_1V8 on In6) their second and third centre vias with
`pour_one.py` moved the board from 753 to **752 open links and 938 to 939
connected pads** -- real but small, because a pour already joins every pad it
physically reaches and the remaining pads are the ones it cannot.

## MIPI lanes: four router attempts, and the measurement that reframes the task (2026-11-28)

The user asked (m12189) for DSI fully connected at 1080p60 and one camera lane at its
maximum rate. Bandwidth is settled and documented in `docs/dsi-csi-bandwidth.md`
(4 x 1.2 Gbps = 4.80 Gbps gross against 2.986 Gbps of RGB888 1080p60 payload). Physical
connectivity is not: **all 20 differential lane nets are fanout stubs**, measured by
`generators/lane_conn.py` as a zero-gap union-find over pads/tracks/vias, which reports
**0 of 20 electrically complete**, i.e. two islands per net, one at the SoC ball and one
at the FPC finger.

### Why the earlier number said otherwise
`generators/lane_drc.py` labelled a pair "routed" when both polarities carried more than
0.5 mm of track. A 1.0 mm fanout stub at each end sums to 2.0 mm and passed, while
DSI_D1P had 18.992 mm of empty space between its two ends. **Track length cannot
distinguish a route from a stub**; only an island test can. `lane_drc.py` is kept because
its per-polarity length and width census is still useful, but its `state` column must not
be quoted.

### The four attempts, each a measured dead end
1. `route_lanes.py` v1: blind multi-source Dijkstra with the goal heuristic multiplied by
   zero (`math.hypot(ni-0, nj-0) * 0`) -- 421x421 x 3 layers, ran 10+ minutes, closed
   0 of 20. Fixed to call `route_short.py`'s tested `astar()`.
2. v2 required start and goal on the same layer (`if L != L2: continue`), which rejects
   every real lane: the SoC side is on In1 after its fanout via, the finger is on F.Cu.
   Measured on DSI_D0P: **In1 is 80.9 % free and both pads are inside the 143,406-cell
   region reachable from that via**, so the route existed and the filter hid it.
3. The exact verifier then caught a real defect in my own code: the path terminated at a
   *grid cell* rather than the pad centre, i.e. up to 0.07 mm short -- visually routed,
   electrically open.
4. `route_lanes2.py` (single-layer In1 route + via-in-pad at the finger) failed on goals
   three times, each fixed for a measured reason: a single centre cell is an island inside
   the inflated blocked field (17 of 20 "no path" although In1 is 80.9 % free); the whole
   pad rectangle is too permissive because a 0.20 mm via needs 0.189 mm to a neighbour
   whose pad edge is 0.200 mm away, leaving 0.011 mm of X freedom (8 refusals); the
   centre column with the full 1.300 mm of Y freedom is the only legal goal set.
   With those fixes it routed **20 of 20 in a dry run**.

### Why 20 of 20 was wrong, and what the corridor really is
Applying that dry run added 952 segments and produced **118 shorts and 159 crossings**: the
verifier only saw pre-existing copper, so lanes were free to cross each other. Registering
each completed lane as an obstacle for the next dropped the result to **1 of 20** -- the
first lane takes the shortest path, which is the middle of the corridor, and splits the
free space into two strips narrower than the 0.32 mm one lane needs. A congestion
surcharge in the A* cost did not change it (still 1 of 20).

`generators/corridor.py` measures the corridor itself rather than trusting either number:
**In1 has 26.9-42.2 mm of free width at every row between y=2 and y=27, i.e. room for
84-131 lanes.** So the corridor is not the constraint. What limits the lanes is that
**each net has exactly one start point** -- its own fanout via at the SoC ball -- and that
via sits in the 0.5 mm-pitch fanout field, where one lane's clearance ring closes its
neighbours' exits. The bottleneck is the escape from the ball field, not the run across
the board.

### The connector fixes the outer end too
`generators/fpc_gap.py` measured the fingers: J901 (DSI 30P) and J1001 (CSI 22P) are both
**0.500 mm pitch with 0.300 mm pads, leaving 0.200 mm of copper gap**. A 0.12 mm track
needs 0.32 mm and a 0.20 mm via needs 0.40 mm, so **nothing can leave the finger field on
an inner layer**; every lane must escape along F.Cu and can only descend once it is clear.
That is why the existing stubs are 1.0-3.5 mm long.

### State recorded, not claimed
The board carries the original fanout stubs and **0 shorts** (`shorting_items = 0`,
`hole_clearance = 0`, DRC 703 with 499 unconnected). Seven shorts that appeared from the
lane experiment were real and were pruned by `prune_shorts.py` (each was a fanout via or a
rail stub landing inside a routed track: WIFI_REG_ON vs DDR3_DQ13/DQ15, HALOW_MISO vs
VDDA_0V9, DDR_RZQ vs DDR3_DQ2, SDIO_D0 vs SDIO_CLK, HALOW_BUSY vs VDDA_0V9, VCC_DDR vs
DDR3_A9). The lane work is therefore a documented negative result, not shipped copper.

### What would actually close it
Route the 20 lanes as a **bundle**, not one at a time: assign each lane a monotonic X
offset from its ball as it leaves, so the escape is a fan-out *pattern* rather than 20
independent shortest paths. That is a different algorithm from A* per net and is the one
honest next step; it has not been written.

## copperline 0.1.0 (the user's own router), 2026-11-30

Two runs, both headless under GOMEMLIMIT=1000MiB, both measured with
kicad-cli pcb drc --format json plus pcbnew GetConnectivity().GetUnconnectedCount(False).
Boards are copies under work/; the shipped board was never replaced.

### Run A - the shipped board as input (inherits 788 unconnected links)

    router route work/cl_in.kicad_pcb --threads 2 --timeout 900 --seed 7

work/cl_report.json: status VIOLATION, connected_terminals 896 of 1653,
failures 686, input_legal False, input_violation_count 655. RSS never passed
115 MB. 30 epochs, 1,786,809 expansions, 85 candidates (74 accepted).

The report's own input_legal False is the load-bearing line: the router refused to
certify the board it was handed, so its VIOLATION verdict is partly a statement about
398 dangling tracks/vias and 29 island fragments that were already there.

Routing a copy of that output forward looked like progress - pcbnew measured
unconnected 783 -> 715 - but kicad-cli found 199 shorting items on it, and
prune_shorts.py could only remove them by deleting 186 + 104 + 12 + 4 + 3 copper
objects, after which the board was worse than the base: unconnected 1039 against
783, and still 24 shorts it could not attribute to a deletable track. Not shipped.

### Run B - a clean input (the experiment Run A implies)

work/cl_clean.kicad_pcb = the shipped board with all 1580 copper objects removed and
the 24 zones refilled, so the board is fully legal:

    router verify work/cl_clean.kicad_pcb   ->  legal true, violations 0

Re-run with --timeout 1500 --seed 11. This separates "the router cannot route this
board" from "the router cannot route a board it also considers illegal".

### What the importer gets wrong, in its own words

- diffpairs: {} - it does NOT auto-detect the MIPI pairs, so every lane is a
  generic net. Any lane work through this router needs the pairs declared.
- "import: copper zone ignored with warning: unfilled zone (no filled_polygon) on
  layer In1.Cu" - the inner rail fills are skipped, so its plane model is optimistic
  and it will route where a pour already is.
- "thru-hole pads fanned to every copper layer (one terminal each)" and
  "non-Manhattan segment imported as-is" - both lossy, in opposite directions.

### A real defect found while measuring the router's input: 7 zones never filled

`analyze` kept printing "unfilled zone (no filled_polygon) on layer In1.Cu", which looked
like a router-import limitation. It was not - it was true. Measured with `pcbnew`:

    In1.Cu zones: 15, ALL at priority 2
    VCCIO1  VCCIO2  VCCIO3  VCCIO4  VBUS_C  WIFI_VBAT  ->  0 filled outlines each
    (VDD_CPU had 2, everything else 1-9)

Every one of those zones has pads inside its own bounding box (VCCIO1/2/3/4 = 3 pads each,
VBUS_C = 9, WIFI_VBAT = 7), so they are not empty geometry - the FILLER was eating them.
Cause: all 15 In1 zones share priority 2 and overlap heavily, so whoever the filler draws
first takes the whole area and the rest collapse to nothing. KiCad fills the HIGHEST
priority number first.

Fix tested: sort the In1 zones by bounding-box area and number them so the smallest gets
the highest priority. Result: all 15 zones fill (VCCIO4 0->5 outlines, VCCIO1 0->1,
VCCIO3 0->2, VBUS_C 0->4, VCCIO2 0->1, WIFI_VBAT 0->2). **Not shipped**, because the
connectivity does not improve (`unconnected 783 -> 784`) and `isolated_copper` rises
`29 -> 49`: a pour only joins a pad where a via or a pad pierces the plane, and those
rails have no vias yet. A second, narrower attempt (raise only the 7 dead zones) was
worse still - it pushed VDD_NPU from 7 outlines to 0 - which is the evidence that the
area ordering, not the individual numbers, is what matters.

The board was reverted to the pre-experiment state (`work/pre_zprio.kicad_pcb`), DRC
427 violations / 0 errors / 0 shorts. **The 7 dead zones remain a real defect** and are
recorded as an open item: they need the area-priority fix AND the vias that make them
useful, and shipping the priority change alone would trade 20 FAB warnings for nothing.

### Clean-input runs: legal in, still cannot finish

Two runs on `work/cl_clean.kicad_pcb` (all copper stripped, zones refilled, `verify` says
`legal true / violations 0`):

| run | threads | budget | status | connected terminals | result |
|---|---|---|---|---|---|
| B (short)   | 2 | 120 s  | TIMEOUT | 29 of 1653 | unconnected 770 |
| C (long)    | 2 | 5400 s | **killed at epoch 55** | - | no output written |
| D (1 thread) | 1 | 900 s  | TIMEOUT | 44 of 1653 | unconnected 739, **64 shorts**, clearance 504 |

Run C is the informative one: it reached `phase CLOSURE`, epoch 55, `remaining 632` of
800 tasks, occupancy 19.8 %, 331 MB RSS - real, monotone progress - and then the process
was terminated with no error line, because a 5400 s budget under a 900 s turn is not
something this machine will let run. That is a scheduling limit, not a router verdict.

Run D shows the same structural disagreement as run A, and it is now explained: copperline
cannot see the pours (`unfilled zone ... In1.Cu`) and cannot see the ground pour on the
outer layers either, so it lays copper wherever it likes on F.Cu/B.Cu and then `kicad-cli`
reports a short against the GND pour it never knew about. Refilling zones after its route
makes it worse, not better (`unconnected 739 -> 893`).

**Verdict, measured: copperline routes this board's plain nets competently when handed a
legal board - 632 of 800 tasks still open at the point it was killed, having started at
800 - but every run ends either out of budget or with pour-induced shorts, and the shipped
board is better than all four outputs on both counters. Not installed.**

### The measurement that settles the routing question

    shipped board, 1580 copper objects   ->  unconnected 783  (tracks bought ~12 links total)
    clean board,  0 copper, pours filled ->  unconnected 795

Stripping **every** track and via from this board costs 12 ratsnest links out of 783. The
1580 objects that took days to place are worth 1.5 % of the connectivity metric, because
the metric is dominated by pads inside the 0.50 mm BGA field that no track can reach at
all - the fanout census says 216 of U1's 223 signal balls do have a via, but the balls
behind them still need a track, and the corridor between 0.25 mm pads cannot hold one.

**So "drive unconnected down" is not a routing task on this board at this geometry.** The
only levers are (a) more board area, (b) a finer process than 0.09/0.10 mm, or (c) accepting
that the hand-off is design-complete with a documented unrouted residue. Stating this
plainly is worth more than another router run.

### What was actually gained this round

- copperline's pour blind spot was **cured**: strip the copper, raise the In1 zone
  priorities so the small rails are not eaten, refill - then it sees **118 planes instead
  of 0** and emits **1 import warning instead of dozens**.
- **7 In1 zones that had been filling to nothing** were found and are now fillable
  (`VCCIO1/2/3/4`, `VBUS_C`, `WIFI_VBAT`, plus `VDD_CPU` damage).
- Both fixes are measured but **not shipped**, because neither improves any shipped number
  (connectivity unchanged, `isolated_copper` 29 -> 49). They are recorded so the next
  attempt starts from them instead of rediscovering them.
