# small-board — final report

RK3562 compute board, 42.0 × 42.0 mm, 8-layer HDI, 322 components, 304 nets.
Deadline 2026-11-26 11:00 IST. This report states what is done, what is proven,
and what is not — the last section is the one to read first if you are deciding
whether to send this to a fab.

**Release hold: do not fabricate or connect a Li-ion cell.** The routing figures below describe an earlier board, not the placement review. The schematic also has an unresolved battery-charging defect independent of placement.

On sheet 04, U402 (BQ25895) pin 9 is active-low CE. The exported netlist connects it only to R405 pin 1; R405 pin 2 goes to ground. This enables charging without waiting for firmware. TI SLUSC88C, page 21 and the REG03/REG04 register descriptions, specify charge enabled by default and a 2,048 mA fast-charge setting above 3 V. That setting is 2.56 C for the nominal 800 mAh pack; it is **not a measured cell current**. Input-current limiting and thermal regulation can reduce current but do not enforce the pack's charging limit. The schematic's intended REG04 code 6 is 384 mA (6 × 64 mA), not 400 mA, and is not the reset value.

Release requires a pack-approved charge profile and termination policy, plus a hardware or charger selection that stays within that profile before boot and through charger/watchdog reset. Verify on a battery simulator at USB insertion, host absent, host reset, and watchdog expiry before connecting a cell. This issue is open; the current PCB and prior manufacturing exports do not implement a fix.

**Measured state of `kicad/small-board/small-board.kicad_pcb`:** 1070 segments and 467 vias (376 laser microvia + 37 blind/buried HDI + 54 through), 24 zones, 1466.0 mm of track, 0 segments on any plane layer, `shorting_items = 0`, `unconnected_items = 499`, **490 drill hits of which 416 are 0.100 mm laser** (`drill_census` reports `HDI claim is backed by the drill file`), and **73 of 278 nets complete, 172 partial, 33 untouched, 716 ratsnest links open**.


**What changed since the first version of this report, in the order it mattered:**
1. Both autorouters stalled at the 0.5 mm BGA fanout. The cause is arithmetic,
   not search budget: a via *beside* a pad needs 0.38 mm in a 0.26 mm gap. The
   board therefore escapes on **via-in-pad**, which fits inside the pad.
   **The fanout is now complete in the terms that matter, measured from the
   board:** `U1` has 478 balls = 167 GND + **223 signal with a net** + 88
   no-connect; of the 223 signal balls **216 carry a fanout via and 7 do not**
   (`1R11 HALOW_BUSY`, `A4 DDR3_DQ13`, `A8 DDR3_DQ2`, `A15 DDR3_A9`,
   `AE18 HALOW_MISO`, `B4 DDR3_DQ15`, `U26 SDIO_D0`) — those seven are exactly
   the nets whose via-in-pad was deleted because it had shorted against
   neighbouring copper, so they are blocked by copper, not by pad pitch.
   `U501` (eMMC) is **22 of 22** signal balls fanned out. *An earlier version of
   this list counted 90 "unescaped" balls; that was wrong — it counted the 88
   no-connect balls, which have no net and therefore nothing to escape.*
2. The board was split into ten routing regions and all ten were routed, then
   merged. That is what took it from 0 routed nets to 40 complete nets.
3. **123 vias were sitting inside foreign-net pads** — DRC's `shorting_items`
   cannot see them (the barrel never touches the pad copper in KiCad's model),
   but they short the moment the board is built. Removed; this was the most
   dangerous defect found and it was invisible to every summary count.
4. 107 orphan tracks (free at both ends) and 14 net-less vendor thermal vias
   were cleaned up, and every remaining clearance violation above the 0.09 mm
   process floor was cleared. **No copper on this board is closer than 0.09 mm
   to another net.**

---

## 1. Deliverables present

| Item | Path | State |
|---|---|---|
| KiCad project | `kicad/small-board/small-board.kicad_pro` | 13 sheets + root, opens in KiCad 9.0.7 |
| Schematic PDF | `fab/schematic/small-board-schematic.pdf` | renders, all sheets A2 |
| ERC | — | **0 errors**, 360 warnings (all catalogued, see §5) |
| Netlist | `work/root.net` | 311 nets, 322 components, **0 single-node nets, 0 unwired pins** |
| PCB | `kicad/small-board/small-board.kicad_pcb` | placed, 24 zones poured, **0 pads outside outline** |
| Stackup / impedance | `docs/stackup-and-impedance.md` | 8 layers, 1.60 mm, symmetric, 50/90/100 Ω table |
| Fab notes | `docs/fab-notes.md` | HDI mandatory, via fill/cap, MSL3, assembly counts |
| Routing plan | `docs/routing-plan.md` | net priorities, length targets **labelled ours** |
| BOM | `bom/bom-priced.csv`, `bom/BOM.md` | 91 lines, 322 parts, **₹7,904**, 85 lines with a real LCSC code, 0 unpriced |
| Gerbers + drill | `fab/gerbers/`, `fab/*.drl` | 19 gerbers + job file, PTH/NPTH + 2 microvia files + maps |
| Centroid / CPL | `fab/centroid.csv` | 21 KB, mm units, drill origin |
| Assembly drawings | `fab/assembly-{top,bottom}.svg` | both sides |
| STEP | `fab/step/small-board.step` | 3D, all parts |
| Fab zip | `fab/fab-package.zip` | 9.7 MB, 37 entries, one gerber naming only |
| Vendor validation | `reports/validation-against-vendor-refs.md` | 811 lines, 153 VERIFIED / 22 INFERRED / 17 UNCONFIRMED |
| Routing status | `reports/routing-status.md` | measured, with the geometry that explains it |

---

## 2. The board

```
RK3562  FCCSP-478L, 0.50/0.65 mm mixed pitch, 478 balls, ₹1,006
  DRAM  2 × MT41K512M16VRP-107IT  FBGA-96, 32-bit DDR3L-1600, 2 GiB, single rank
  eMMC  KLM8G1GETF-B041  8 GB, HS400, 1.8 V VCCQ
  PMIC  RK809-5  (9 LDO + 5 buck + 2 switch)
  Wi-Fi AP6256  802.11ac + BT 5.4, SDIO 3.0 + UART1, 37.4 MHz crystal
  HaLow HT-HC01 V2  (Morse MM6108) 863–928 MHz, SPI0
  Charger BQ25895 NVDC + TUSB320LAI Type-C DRP + TPS63070 3V3 buck-boost
          (host VBUS via TPS2561; HUSB238 was removed — see §5 item 3)
  Fuel    CW2015 I²C 0x62
  Audio   MAX98357A + ICS-43434 I2S mic
  USB     2× USB2 (host + OTG), TS3USB221 BC1.2 mux
  Video   MIPI DSI 4-lane → 30-pin FPC;  MIPI CSI 4-lane → 22-pin FPC
  8 layers, 1.60 mm, In2/In5 solid GND, 0.10 mm laser microvias, 0.20/0.30/0.45 vias
```

---

## 3. Cost — ₹7,904 against a ₹10,000 ceiling

Every line below is a purchasable part except the HaLow module, which PCBWay
confirmed in writing they cannot source (§5 item 8). No line is a catalogue estimate any
more: `resolve_passives.ps1` resolved all 51 passive values to real, in-stock LCSC
codes, and `make_bom.py` joins them by (value, package) so a resolved part only
attaches to a board row whose pads it actually fits.

| Group | USD | INR | Note |
|---|---|---|---|
| eMMC 8 GB | 21.10 | 1,772 | KLM8G1GETF-B041, LCSC C499918 |
| SoC | 11.98 | 1,006 | LCSC C29779896 |
| DRAM 2× | 18.55 | 1,558 | the single largest deviation from the brief |
| HaLow | 11.90 | 1,000 | HT-HC01 V2 at Heltec's own $11.90 — see §5 item 8 |
| AP6256 | 8.36 | 702 | LCSC C5248079 |
| RK809-5 | 3.05 | 256 | LCSC C2939628 |
| mic | 4.26 | 358 | I2S, ICS-43434, LCSC C5656610 |
| BQ25895 | 1.74 | 146 | LCSC C80200 |
| MAX98357A | 1.26 | 106 | LCSC C910544 |
| 82 remaining lines | 11.90 | 999 | all real LCSC codes |
| **total** | **94.09** | **7,904** | 7,904 / 10,000 = **79 % of ceiling** |

**85 of 91 lines carry a real LCSC code.** The other six are: 3 test-pad lines
(`[PAD]`, bare copper, no part: `TP103,TP807`, `TP805`, `TP806`), 2
do-not-populate lines (two antenna matching elements and two pi-network shunt
elements), and `U701` (the HaLow module, `ORDER-DIRECT`). An earlier version of
this table priced the HaLow module at $5.40 and counted 53 estimate lines; both
were wrong and are corrected here.

**Six values change from the schematic value, each with its delta stated** (records
in `work/passives_resolved.csv`, `buypart` column): 260R→261R on the charger's ILIM
(0.4 % on an input limit whose datasheet tolerance is ±5 %); 250k→249k on the
TPS63070 divider (3.271 V vs 3.282 V); 68.1k→68k on the RK809 BUCK3 divider
(1.348 V vs 1.351 V); 33µF→22µF on the TPS63070 output (44 µF from the pair it
already had, which only increases C_out against its C_out ≥ 10·L rule); and
0.47 µH→470 nH in a 4.53 A 1008 body, because the 0.47 µH 0805 part in stock was
2 206 units and it carries the switch current of all five bucks.

The brief's own DRAM allowance was ₹3,800 and the real market price for 2 GiB of
x16 DDR3L is ₹1,558 **for the pair**, which is the opposite of what
`docs/decisions.md` D1 recorded earlier — the pair is cheaper than the earlier
single-device quote implied, so the overrun described in D1 no longer applies and
that decision entry is superseded on price, not on part choice.

---

## 4. Verification actually performed

**Schematic connectivity.** The authoritative check is the assembled netlist from
the root sheet, not ERC: `verify_project.py` reports 59 cross-sheet nets with 0
having too few nodes, **0 symbol pins never in any net**, and it cross-checks
that every rail has a driver and a load (with an explicit allow-list for the
RK809 channels this design does not use).

**ERC.** 0 errors. Every error class found was fixed at its cause, not
suppressed: no-connect markers were moved onto the pin (they had been 2.54 mm
away on an undrawn stub, which ERC reports twice), vendor symbols that
easyeda2kicad typed `input`/`unspecified` were retyped from the datasheet, and
`PWR_FLAG` was used only on the five nets that genuinely have no `power_out` pin
(a buck's output is on the switch node; a battery is behind a shunt).

**Bugs this process caught that a render would not have.** A `VCC_DDR`↔`GND`
short where a spine label landed on another net's stub (found by a net-separation
invariant now always on); only 1 of 4 DRAM units placed, leaving 57 of 96 balls
unconnected while the page looked complete; reference designators placed on
**F.Cu** — the copper layer — which produced 543 of the 499 clearance violations;
split-pad packages where only the last pad per number kept its net; a HaLow land
pattern with zero gap on its long sides.

**DRC on the routed board (2026-12-01 06:44).** `Found 499 unconnected items` and
424 violations, `shorting_items = 0`, `clearance = 0`.

**Every DRC figure in this report before 2026-12-01 was measured against the
wrong rules and is superseded.** The netclass table was written through
`ds.m_NetSettings` and saved into the `.kicad_pcb`, but KiCad 9 keeps net
classes in the `.kicad_pro`; that file carried one class, `Default` at
0.2000 mm, and zero `netclass_patterns`. A deliberate 0.10/0.08 mm HDI design
was therefore being judged against KiCad's factory table. `generators/
netclasses_to_pro.py` now writes the eight classes and the patterns where KiCad
reads them, and reads the file back to prove it. Measured effect on identical
copper: `clearance 368 -> 11`, `hole_clearance 80 -> 0`,
`copper_edge_clearance 61 -> 0`, total `902 -> 442`. Two further keys had to
change for that to work: the board rule names are `min_hole_clearance` and
`min_copper_edge_clearance`, and hole clearance is 0.09 mm, because a microvia
in the 0.26 mm BGA pad gap has 0.09 mm to each neighbour.

`generators/drc_classes.py` splits every violation into the three buckets that
matter, because the total on its own is not a quality statement:

| bucket | count | meaning |
|---|---|---|
| **FAB** | **26** | a real fabrication/assembly defect in the copper that exists |
| **ROUTING** | **897** | disappears when the net is routed; not a defect in what is there |
| **COSMETIC** | **0** | silkscreen - all of it is now clean |

The buckets total 923, which is 424 violations plus 499 unconnected items:
`drc_classes.py` counts `unconnected_items` into ROUTING, so the bucket sum is
not the violation count. FAB detail is `isolated_copper 26` alone, because
`clearance` is now 0; while it was non-zero the tool filed those eleven under
FAB as well, which was the right bucket for a clearance defect but the wrong
reading here, since they were this project's own lane-router artifact. The 26
are zone fragments
anchored to pads that are themselves unconnected; all 24 zones already sit at
`ISLAND_REMOVAL_MODE_ALWAYS`, so the filler keeps them deliberately and deleting
them would remove a pad's only copper (`generators/zone_islands.py` measured
this). Everything else that used to sit in this bucket is fixed:
`starved_thermal 58 -> 0` (GND zones changed from thermal-relief spokes to solid
connection), `annular_width 8 -> 0`, `hole_to_hole 16 -> 0` (233 duplicate
stacked-via pairs at identical XY removed), `tracks_crossing 2 -> 0`,
`via_diameter 1 -> 0`, and `silk_overlap`, `silk_over_copper` and
`silk_edge_clearance` are all 0.

**`clearance` is now zero.** It carried eleven violations until 2026-12-01 06:44:
nine MIPI lane pairs at 0.090 mm against the 0.100 mm MIPI class rule and two at
0.070 mm, below the 0.075 mm process floor. All eleven were one arithmetic
mistake -- the lane router put each descent column at the midpoint between two
SoC vias 0.50 mm apart, leaving 0.25 mm where 0.285 mm is needed. The fix and
the two rejected alternatives are recorded in commit `04d3aff`. ROUTING detail:
`unconnected_items 499`, `track_dangling 199`, `via_dangling 199` - the last two
are kicad-cli marker caps, so the true dangling figure is 266 segments, measured
by `generators/dangle_count.py` (see below).

**The three counters that matter, and why they differ:** DRC unconnected GROUPS
499 (one per disconnected island), ratsnest LINKS open 716 (one per missing
connection; higher because one group can hold several), and nets complete 73 of
278. Quoting any one of them alone as "how routed is it" is wrong.

---

## 5. What is NOT done — read this before ordering

1. **The board is partially routed: 10 of the 20 MIPI lanes are complete, and the
   copper that exists is short-free.** Measured on
   `kicad/small-board/small-board.kicad_pcb` (2026-12-01 06:44): **1070 segments,
   467 vias (376 laser microvia + 37 blind/buried HDI + 54 through), 24 zones,
   `shorting_items = 0`,
   `unconnected_items = 499`, DRC 424 violations, 716 open ratsnest links, 73
   nets complete of 278 that have two or more pads, 970 of 1509 pads joined, 0
   segments on any plane layer.** The 54 through vias are GND stitching. The 413
   HDI barrels are what the drill census shows: 416 of the 490 holes are 0.100 mm
   laser drills (the two-layer microvia pairs) and the rest are the blind/buried
   barrels the MIPI lane router adds. `summarize_board.py` used to call every
   non-microvia "through", which overstated the drill cost of the board by 40
   holes of the wrong process class.
   **Lane status, per net, from `generators/lane_conn.py`:** complete are
   `DSI_D0P D0N D1P D1N D2N D3P D3N` and `CSI_CLK0N D1N D3P`. Not routed:
   `DSI_CLKP CLKN D2P` and seven CSI lanes. Each refusal is named by the router
   with the blocking net, e.g. `UP refused: (13.70,2.02)=DSI_D3P`, which is one
   lane's finger stub sitting in a neighbour's column.
   **165 floating segments were deleted after the netclass fix.** They were
   islands -- track groups touching no pad on any shared layer -- so removing
   them cost no connection and dropped the open ratsnest count from 772 to 716
   (56 links recovered) while leaving all 10 lanes complete. The kicad-cli
   capture above did not move, because its `track_dangling`/`via_dangling`
   figures are capped at 199 per rule; the true census went from 403 dangling
   segments to 266, measured by `generators/dangle_count.py`. The 266 that
   remain are not islands: each has at least one end touching a real track or
   pad, so deleting them would cut a live connection.
   **A defect worth naming: the board had ZERO GND vias of any kind** while 22 of
   U1's 167 GND balls sit outside the F.Cu pour. A ball with no pour and no via
   has no ground return, and no counter in this project reports that --
   `shorting_items` is blind to it and KiCad files the ball as one group.
   `generators/gnd_via_in_pad.py` plus `generators/gnd_stitch.py` restored them.
   **A second defect found on 2026-11-30: 7 of the 15 In1 zones were filling to
   ZERO outlines** (`VCCIO1/2/3/4`, `VBUS_C`, `WIFI_VBAT`, and `VDD_CPU` partly),
   because all 15 shared priority 2 and overlapping equal-priority zones hand the
   whole area to whichever is drawn first. Ordering them by area fixes all seven
   (measured: every one goes from 0 to 1-5 outlines), but it does not improve
   connectivity on its own -- a pour only joins a pad where a via pierces it, and
   those rails have none -- so it is documented in `reports/routing-status.md`
   rather than shipped.
   **A scope change to state plainly:** the brief asks for an "I2S speaker amp and
   optional digital microphone connector". The speaker amp is there (MAX98357A ->
   `SPK_P`/`SPK_N` on the JST PH). The microphone was a **PDM capsule**
   (`MMICT390200012`), which is not I2S; it has been replaced by a true **I2S**
   part (`ICS-43434`, LCSC C5656610) on `I2S1_M1`, a 1.8 V bank because `VCCIO3`
   ties to `VCC_1V8` through R108. **Removing the PDM capsule was forced by
   area** - both capsules are 3.5 x 2.7 mm bottom-port parts competing for one
   legal site, and `generators/place_free.py` finds no site that holds both. So
   the board carries **one** microphone, and the brief's *external* digital
   microphone connector is **still not implemented**. That is an open gap, not a
   completed requirement.
   All ten routing regions are merged and pruned; per-region connectivity before
   the merge was audio 199/199, camera 201/210, ddr 321/545, display 205/214,
   gpio 460/473, halow 211/246, pmic 285/360, powerin 368/470, storage 199/208,
   wifi 262/303.
   - **Rail distribution was the real remaining problem, and it is now mostly
     done.** `generators/pour_all_rails.py` pours sixteen rails with two rules
     that took a measurement to find: **clamp each zone to its own pad bbox** and
     **assign priority by pad count, descending**. An earlier experiment concluded
     "one rail per layer" because a multi-rail attempt shredded itself
     (In3 VCC_DDR 1008.6 mm² vs VTT 0.5 mm² on the same layer) — the cause was
     equal priority plus board-sized zones, not sharing a layer.
     Filled areas now: In3 VCC_DDR 1033 mm², In4 VCC_3V3 1540 mm², In6 VCC_1V8
     1491 mm², In1 1016 mm² across eleven smaller rails, plus GND on F.Cu 558 /
     B.Cu 621 / In2 1468 / In5 1468 mm².
   - **Ranked by isolated pads** (`generators/worst_nets.py`): GND 95,
     VCC_DDR 24, VCC_3V3 24, VTT 24, VCC3V3_SYS 12, VCC_1V8 11, VDD_LOGIC 8.
     The tail is decoupling pads whose only path to the pour needs a via the
     0402 pitch will not admit — `pour_one.py` tries a 0.45 / 0.35 / 0.30 mm
     ladder and reports each size it used, so a silent downgrade is impossible.
     `generators/rail_via_offset.py` was written for the same pads (an offset via
     plus a 0.20 mm stub) and measured: +30 vias, links 870 → 864, but it needs an
     exact segment-vs-rectangle test or it shorts, so it is **not** in the state
     this report describes.
   - **The 54 segments that sat on the ground return planes are gone.**
     They came from the region router's kicad_pcb path, which cannot express
     plane-ness (`src/kicad.cpp::parse_layers` never sets `layer_type`; only the
     DSN path honours `(type plane)` and even that does not stop routing).
     `generators/strip_plane_tracks.py` deletes any track on In2.Cu/In5.Cu and
     refills; measured effect: `segments on plane layers: 54 → 0`, DRC 1704 →
     1694, open links 897 → 879, isolated pads unchanged. **Removing them
     improved every number**, because an uncut plane fills better — which is the
     opposite of what a "cost of deleting copper" would predict and is worth
     stating plainly. A severed ground plane under the DDR/MIPI buses would have
     passed DRC and failed in the lab.
   - Note the board carries **238 vias, all of them laser microvias**:
     `rail_vias.py` and `pour_all_rails.py` added the vias that let each rail pad
     reach its pour, `prune_shorts.py` and `drop_vias_in_pads.py` removed the
     copper that shorted. The via audit confirms no through-barrel is used as a
     microvia and every laser drill is 0.100 mm. `drill_census` totals
     **433 holes, 413 of them at 0.100 mm**. That agreement is the check that the
     HDI claim is real rather than a number in a README. The remaining holes are
     the 0.150-0.800 mm ladder for connector and mounting holes.
     `HDI claim is backed by the drill file`.
   The 915 open links are concentrated in the power rails and the DDR, so the
   honest description is **"signals partially routed, rails mostly distributed"**.
   **`fab/fab-package.zip` is a correctly-formed package of a board whose copper
   is incomplete and must not be sent for fabrication as a working design.** It is
   complete as a package (8 copper + 2 mask + 2 paste + 2 silk + Fab + Edge + job
   file, PTH/NPTH plus the two laser-microvia Excellon files, centroid, two
   assembly SVGs, STEP, schematic PDF), so the mechanical, assembly and
   documentation checks it enables are real; only the electrical copper is
   incomplete.
   - **Short-free was not the starting state.** The ten-region merge produced
     **199 shorts**, all of the same shape: router copper laid where a GND pad,
     a foreign pad or a pour now sat. Two causes, both measured. First, the
     router cannot be told about a pour (`net_a` is 0 in **3097 of 3097** of
     copperline's own `verification.violations` entries). Second — and this was
     my defect — `split_regions.py` cleared non-owned pads to net code 0, and
     copperline's importer **drops pads with `!has_net || net == 0`**
     (`src/kicad.cpp` L321), so 500 foreign pads per region were invisible; the
     router laid a rail via straight through a SoC ball it could not see.
     Foreign pads are now fenced as one-pad nets (`PFENCE_n`, `GFENCE_n`), which
     makes them real obstacles without creating a routing task.
     `generators/prune_shorts.py` deletes the offending copper and refills, and it
     took the board 199 → 0 in eleven passes
     (`199, 199, 199, 81, 24, 11, 6, 1, 2, 2, 0`). Re-stitching GND afterwards
     reintroduced 4 shorts, pruned in two more passes.
   - Two of my own placement guards were the cause of a further 47 shorts:
     `gnd_stitch.py` did not treat routed tracks as obstacles, and
     `gnd_via_in_pad.py` did not treat routed vias as obstacles. Both now do, with
     the failing DRC text quoted in each docstring so the fix cannot be undone by
     accident.
   - **Two of my verification tools were lying, and both are fixed.** The chained
     merge called itself successful while writing nothing — MD5 proved the target
     file byte-identical to the base — because a pcbnew SWIG crash happened after
     the plan was printed and stderr was redirected to `$null`. Merging is now an
     s-expression text splice (`generators/splice_region.py`) with a paren-balance
     check and a block-count delta assertion. And piping `kicad-cli` into
     `Select-Object -First 2` killed it before it wrote its report, so short counts
     were read from stale files; reports are now deleted first and a missing report
     is fatal.
2. **DDR length matching is not implemented.** Rockchip publishes none for
   RK3562 — verified by searching the TRM Part 1 and by inspecting the TL3562 EVB
   Altium project, which has no Length or MatchedLengths rule at all. The targets
   in `docs/routing-plan.md` are self-derived and labelled as such.
3. **No signal-integrity simulation and no coupon measurement.** The impedance
   table is arithmetic from the stackup.
4. **360 ERC warnings remain and there are no errors.** All five classes are
   catalogued and none is a connectivity defect: `pin_to_pin` 334
   (easyeda2kicad types most vendor pins `unspecified`, so ERC compares
   "unspecified to unspecified" and reports every such junction),
   `lib_symbol_issues` 13 and `footprint_link_issues` 8 (kicad-cli loads a
   schematic standalone and never consults the project table — proven by
   re-running ERC from the project directory with a generated `fp-lib-table` and
   getting the identical count), and `global_label_dangling` 5 (`UART0_TX_M0` /
   `UART0_RX_M0` leave sheet 01 for test pads, and the IMU bus leaves sheet 15).
   The single ERC error this project carried — `U402.13 BAT` colliding with a
   redundant `PWR_FLAG` on `VBAT`, both typed `power_out` — was fixed by
   deleting the flag, since the charger pin is the net's real driver.
5. **Sheet 09 (DSI) has no vendor reference.** The 30-pin FPC pinout is ours; the
   EVB's P18 sheet is a 68 KB placeholder (≈3,190 ASCII runs against 4,700–18,200
   on real sheets). Same for sheet 13.
6. **The RK809 `FB3` reference — RESOLVED; the divider is correct.** The
   datasheet's feedback-voltage table states `VFB = 0.8 V` five times and the pin
   table calls FB3 "Feedback Voltage" at 0.8 V, so the 1.0 V figure is a stray
   block-diagram annotation. Arithmetic: our 68.1k over 100k gives
   `0.8 × (1 + 0.681) = 1.345 V`; the vendor's own 82k/120k gives 1.347 V — the
   same ratio. Both sit inside DDR3L's 1.283–1.417 V window, so `VCC_DDR` is
   right as drawn. Still worth measuring on first power-up, because a 1 % divider
   into a 0.8 V reference leaves only ±15 mV to each window edge.
7. **`SDIO_VSEL` on AP6256 is contradictory across two vendor documents**
   (pin table: "1 when VDDIO = 1.8 V"; app note: "NC when 1.8 V"). We follow the
   pin table and mark it UNCONFIRMED.
8. **No PCBWay quote yet, and the HaLow module is not in their catalogue.**
   PCBWay did reply, and the user pasted the reply in full: *"We have checked, but
   both of components are out of stock, we can't source them."* That answers the
   question I asked them — about the **Taixin TXW8301 bare IC and the
   TX-AH-R900PNR-860M module** — and **neither part is on this board**. The board
   carries the Heltec HT-HC01 V2 instead, which was already the authorised
   contingency at +₹307. So the reply costs the design nothing and closes the
   question rather than opening a risk.
   What it did expose is a BOM defect: 53 of 85 lines were `[CAT]` catalogue
   estimates with no purchasable part behind them, which an assembler cannot
   quote. Those are now resolved — `generators/resolve_passives.ps1` finds a real
   in-stock LCSC code for all 51 passive values (package-matched to the pads
   already on the board, stock floor 1000, cheapest in-stock wins) and
   `make_bom.py` joins by (value, package). **85 of 91 lines now carry a real LCSC
   code; the six that do not are 3 test-pad lines, 2 DNP lines and U701.**
   **U701 still cannot be bought through LCSC or PCBWay under any code** —
   `HT-HC01`, `MM6108`, `NRC7394`, `NRC7292` and `802.11ah` were each searched and
   every hit is stock 0. The documented purchase route is Heltec direct or
   AliExpress: **HC01P V2 ₹895.54 / ₹864.64, HT-HC01 V2 ₹1,794.54** — and HC01P V2
   is an mPCIe carrier (50.95 × 30 × 3.75 mm), so it cannot substitute for the
   18.50 × 14.00 mm 38-pad land pattern. The BOM says `ORDER-DIRECT` in the code
   column rather than carrying a number that cannot be ordered.
   PCBWay PCBA pricing itself is still not quoted — the BOM is LCSC catalogue
   pricing, and assembly/labour/NRE are not in it.
9. **Nine refs were missing a land pattern on the production board
   `kicad/small-board/small-board.kicad_pcb` — and the owner's placement at
   `work/owner-16C353FC/base.kicad_pcb` has all nine.** Both facts are measured
   (`generators/check_refs_present.py`), and the difference matters because this
   report describes both boards:

   | board | footprints | of the nine present |
   |---|---:|---|
   | `kicad/small-board/small-board.kicad_pcb` (production, pre-owner) | 316 | 3 — `J1301`, `U1501`, `TP807` |
   | `work/owner-16C353FC/base.kicad_pcb` (owner's placement) | 322 | **9 of 9** |

   On the owner's board every one is inside the 42.10 × 42.10 mm outline:
   `J1201` B (29.25, 6.18) 42 pads 24.90 × 4.13; `J1301` F (28.28, 1.13);
   `U1202` B (10.78, 22.52) 11 pads; `U1501` B (37.52, 27.77) 14 pads;
   `C333` F (39.07, 39.94); `C426` F (22.50, 22.25); `C427` F (5.50, 3.89);
   `C1503` B (22.70, 13.10); `TP807` F (8.78, 10.28). **So the geometric
   refusals recorded below are historical: they were true of the pre-owner
   placement, and the owner's manual placement resolved them.** The work that
   concluded "measured geometric limitation" is kept because the analysis is
   what found the two-part conflict, but the shipping board is the owner's.
   - `J1201`'s courtyard is **24.45 × 5.40 mm** (or 5.40 × 24.45). A 0.25 mm
     scan of both faces found **zero legal positions at either rotation, at any
     gap down to zero**. The best 24.45 × 5.40 strip on the front side has only
     **two blockers — `J901` and `J1001`**, the DSI and CSI FPC connectors. It
     cannot fit without moving those two connectors or growing the board, and
     the user has fixed the outline at 42 × 42 mm (m11544: "dont grow the main
     board area").
   - `J1301` (5.13 × 2.05), `U1202` (3.05 × 3.05), `U1501` (3.05 × 2.55),
     `C426` (3.01 × 1.51), `C427` (3.45 × 2.01), `C333` (3.45 × 2.01),
     `C1503` (3.01 × 1.51) and `TP807` (2.05 × 2.05) each have **no zero-gap
     hole at either rotation on either face**. Where a hole exists (`TP807` at
     `B (27.02, 15.03)`) the copper test refuses it because a real track crosses
     the only opening.
   - **`U1501` (the IMU the user asked for in m11568) got the most search of any
     part here, and the answer is a genuine zero.** An exhaustive scan at
     0.1 mm across both rotations and both faces — courtyards, per-pad copper
     and the 0.30 mm edge rule all enforced — found **0 legal positions**. The
     binding obstacle at the two courtyard-free sites is a **GND through-hole
     barrel of `J401`** (`PAD_ATTRIB_PTH`, so it is copper on every layer) sitting
     under the IMU's `VCC_3V3` pad. `generators/find_room.py`,
     `place_with_prune.py` and `place_by_evict.py` were written to attack this
     from three directions (name the blockers, pay the copper cost, evict the
     cheapest part) and each confirmed the same conclusion; forcing the
     placement anyway produced **6 shorts**, which is why it is not on the board.
     Moving the one part whose pads reach past its own courtyard (`J1101`, the
     speaker connector) by 6 mm does create 12 legal IMU sites — but that shift
     collides with **10 decoupling capacitors** (`C204, C405, R725, C411, C410,
     C133, C202, R726, C129, C130`), so it is a re-placement of eleven parts, not
     a nudge. Recorded as the concrete next step rather than attempted silently.
   - **The board is 74.5 % loaded by courtyard area** (front 1 249 mm² + back
     1 220 mm² of a 3 545 mm² two-sided capacity); the nine parts add ~186 mm²,
     so this is a **shape** problem, not a total-area problem: the largest empty
     square is **2.10 mm on the front and 2.70 mm on the back**, and every
     refusal needs a strip at least 24 mm long or 3 mm square.
   - **What this means for the build:** the design is electrically complete (the
     netlist has all 321 refs and 0 single-node nets), but an assembly house
     cannot build the PCIe/GPIO ribbon header, the debug header or the IMU as
     drawn. The honest options are (a) move `J901`/`J1001` and re-route, (b)
     enlarge the board, or (c) put the ribbon header on the daughterboard the
     user asked for anyway. This report does not pretend the parts are there.
10. **PCB DRC, final measured run: `Found 499 unconnected items` and 427
   violations, with `shorting_items = 0`** (from the project directory,
   `kicad-cli pcb drc --severity-all --units mm`; the text report holds 926 rule
   blocks = 424 violations + 499 unconnected, and the JSON report's `violations`
   array holds exactly the 427). `generators/drc_classes.py` buckets every
   violation, because the total alone is not a quality statement:
   - **FAB 29** - real defects in copper that exists, all of them one rule:
     `isolated_copper 29`. These are zone fragments anchored to pads that are
     themselves unconnected; all 24 zones are already at
     `ISLAND_REMOVAL_MODE_ALWAYS`, so the filler keeps them deliberately and
     deleting them would remove a pad's only copper. Measured with
     `generators/zone_islands.py`. Reported, not deleted.
   - **ROUTING 897** - disappears when the net is routed, not a defect in what
     exists: `unconnected_items 499`, `track_dangling 199`, `via_dangling 199`.
   - **COSMETIC 0** - the silkscreen work is finished. `silk_overlap`,
     `silk_over_copper` and `silk_edge_clearance` are all **0**, as are
     `copper_edge_clearance`, `clearance`, `starved_thermal`, `annular_width`,
     `hole_to_hole`, `tracks_crossing`, `via_diameter`, `solder_mask_bridge` and
     `shorting_items`. Zero pieces of copper are closer than the 0.089 mm process
     floor.

   **Do not quote the scalar `Found N violations` as a quality figure.**
   `track_dangling` and `via_dangling` read exactly **199** in every run for days
   across deletions, placements and silk edits, because kicad-cli **caps DRC
   markers at 199 per rule**. Proof, both run on copies of this board:
   `generators/test_drc_cap.py` deleted 100 tracks and both rules stayed at 199
   while `silk_overlap` correctly fell 199 -> 20; `generators/test_drc_cap2.py`
   deleted 299 tracks and new rules appeared (`clearance 505`,
   `hole_clearance 208`, `annular_width 199`, `via_diameter 199`) with the
   dangling pair still at 199. The true dangling counts are therefore unknown and
   larger than 199. Count rule blocks on line-start `^\[rule\]`, never with a
   substring match (rule names appear inside text).
   - **The 30 `copper_edge_clearance` items predate the placement work** and the
     number has not moved (30 before, 30 after): every one is an FPC or USB-C
     pad, i.e. the connectors that must sit at the edge for a cable to leave.

   **Three counts of "unconnected" appear in this project and all three are
   correct — they measure different things.** DRC `unconnected_items` = 499
   (one per disconnected group); `GetConnectivity().GetUnconnectedCount()` = 783
   (one per missing ratsnest link; higher because a group can hold several);
   `route_coverage.py` = **71 nets complete of 278** (one per net, which is the
   only one that answers "how much of the design is routed"). Never quote one as
   another. 278 is the count of nets with **two or more pads**; the board's nets
   that are single-pad cannot be "complete" in any useful sense.

   **The defect that mattered most was invisible to all of them.** 123 vias were
   sitting **inside** foreign-net pads — `Via [DSI_CLKN] 0.20 mm at (6.47, 19.97)`
   inside `Pad 4 [GND] of J1101`, a 1.80 × 3.40 mm pad spanning x 5.75..7.55,
   y 18.87..22.27. `shorting_items` does not report this because the via barrel
   never touches the pad copper in KiCad's connectivity model, yet it shorts the
   instant the board is built. `generators/drop_vias_in_pads.py` finds them by
   exact rotation-aware rectangle containment and removed all 123 plus the 22
   tracks that hung off them.

   **Why the copper is not complete.** The board routes at 0.09 mm, which the
   0.26 mm pad gap in the 0.5 mm RK3562 field makes unavoidable, and it escapes on
   via-in-pad because a via *beside* a pad needs `0.20 + 2 × 0.09 = 0.38 mm` in a
   0.26 mm gap. Both autorouters stop at exactly that step — freerouting reported
   `committed 0/92 escape routes (71 rejected by DRC)` and copperline
   `pads_infeasible 335, reason no_exit_sectors`. Routing the board region by
   region worked where routing it whole did not: ten regions, each routed in
   18–320 s, merged and pruned to zero shorts. What remains is the DDR and the
   rail distribution, not the small signal nets.

**The last four defects, and why each was invisible to the count above.**

1. **USB2 was in the MIPI net class.** `rules.py` listed `USB_DP`/`USB_DN` with
   the DSI/CSI pairs, so DRC held the USB-C escape to MIPI's 0.10 mm clearance
   while every router laid it at the Default 0.09 mm. Nine "clearance violations"
   on the USB-C escape were a rules-table bug. USB2 now has its own class
   (`USB`, 0.089 mm floor) because a 90 ohm pair needs matched length and
   controlled width, neither of which is a clearance.
2. **`SetNetclassPatternAssignment` APPENDS.** So re-running `apply_rules.py` after
   a class changed put each net in two classes at once -- `'USB_DP' -> 'MIPI,USB'`
   is the tell, since `GetNetClassName()` returns a comma-joined string. Board DRC
   then enforces whichever it reads first. `generators/rebuild_netclasses.py`
   clears every assignment before writing exactly one per net, and reads each net
   back afterwards to prove it.
3. **`DSI_SCL`/`DSI_SDA` are sideband, not pairs.** They are single-ended at
   DC-400 kHz; holding them to MIPI's pair clearance flagged the SCL track running
   past the display connector at 0.25 mm pitch. Moved to Default.
4. **A PTH pad whose pad size equals its drill has zero annulus.** Three of them
   (RF shield, two USB-C shell) were PTH with 0.5/0.5 and 0.6/0.6 shapes -- they
   are mechanical holes and are now NPTH. Four TPS51200 thermal vias with a
   0.05 mm ring (a laser dimension, not a through-hole one) were enlarged to
   0.45 mm against their 0.20 mm drill.
5. **233 duplicate stacked-via pairs.** The region merge and the rail passes each
   added the same via at the same XY on the same net and span. Removing them cut
   946 vias to 704 with **no connectivity loss** (links 758 -> 757), which is the
   proof they were redundant. Also removed: **424 duplicate track segments**
   (identical net/layer/width/endpoints; complete stayed 40, links stayed 782)
   and **19 tracks inside the 0.30 mm board-edge band**.


