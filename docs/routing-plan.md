# Routing plan

This board is routed by freerouting over Specctra DSS/SES (`work/board.dsn` →
`work/board.ses`), then the session is imported into the board. Anything the
router cannot finish is listed honestly in `reports/final-report.md` rather than
described as complete.

**Rockchip publishes no RK3562 length-matching or impedance rule** (verified: zero
hits across TRM Parts 1 and 2, and the vendor EVB Altium project contains no
Length or MatchedLengths rule at all). Every target below is therefore OURS and is
labelled ours. They are derived from the 1600 MT/s UI of 625 ps and from the
physics of a fly-by DDR3L bus, not copied from a vendor document.

## The four escape problems

| Area | Pitch | Problem | Approach |
|---|---|---|---|
| RK3562 BGA | 0.5 mm inner / 0.65 mm outer, 478 balls | 26×26 grid cannot escape on through-vias | microvia escape on F.Cu to In1, then In1/In3 for the DDR and MIPI fan-out |
| MT41K512M16 (×2) | 0.8 mm, 96 balls | 32-bit bus must reach both DRAMs | fly-by CA, byte-lane-swapped DQ |
| RK809-5 | 0.35 mm, 68 pins + EP | 0.35 mm pitch is beyond a standard 8-layer through-via escape | microvia to In1, power on In4 |
| AP6256 / HT-HC01 | 0.9 mm / 1.5 mm | no escape problem, but RF needs a clean reference | microstrip over In1 / In6 with a ground pour keep-out |

The 0.5 mm-pitch inner ring is the constraint that dictates the HDI class. There
is no standard-8-layer answer to a 478-ball mixed-pitch BGA at this board size.

## Net ordering (what the router is told to route first)

`generators/rules.py` assigns classes, and freerouting orders by net length and
class. Priority that matters:

1. **RF** — `ANT`, `WL_BT_ANT` (2.4/5 GHz), `HALOW_ANT`, `HALOW_ANT_RF` (868/915 MHz).
   Keep 50 Ω, no via, no crossing a plane split, antenna connector 2 mm from the
   radio feed.
2. **DDR3L** — `DDR3_*` (32 DQ + 4 DQS pairs + 16 A + 3 BA + 10 control + CLK).
   Byte lanes are swappable; bits within a lane are NOT.
3. **MIPI** — DSI clock+4 lanes, CSI clock+4 lanes.
4. **USB2** — differential 90 Ω, short.
5. **Power** — 20 rails, most from the RK809's own pins.
6. Everything else.

## Length targets (ours, not vendor-published)

| Group | Target | Basis |
|---|---|---|
| DQ within a byte lane | ±0.5 mm of each other | 1600 MT/s, 625 ps UI, ~6 ps/mm in stripline |
| DQS to its DQ group | matched to the group, ±0.5 mm | same |
| CA (A/BA/RAS/CAS/WE/CKE/ODT/CS) | fly-by, stub < 3 mm to each DRAM | DDR3L fly-by topology |
| CLK to CA | CLK shorter by 5–10 mm | clock arrives with the address, not before |
| DQ byte lane to byte lane | no requirement | lanes are independently trained by the PHY |
| DSI/CSI lane pairs | intra-pair ±0.1 mm, inter-pair ±1 mm | MIPI D-PHY 2.5 Gb/s |
| USB2 pair | intra-pair ±0.15 mm | 480 Mbps, generous |
| RF | no length match, 50 Ω continuous | |

**Skew is handled in-PHY.** The RK3562 DDR PHY does per-bit de-skew, DQS gate
training, write leveling and read training; it is why Rockchip ships no board
rules. The targets above reduce training effort and eye closure, they are not a
correctness condition, and that distinction is stated because the difference
between "must" and "should" is what a reviewer needs.

## Ground and reference rules

- In2 and In5 are solid ground, edge to edge, no splits — the DDR bus and every
  MIPI pair reference one of them through 0.10–0.20 mm of dielectric.
- No signal crosses a plane void. `check_board.py` reports courtyard occupancy
  per side, and the DRC reports copper-to-edge; neither proves reference
  continuity, so this is a review item, not a measured one.
- The two antennas and their feed lines get a ground keep-out under the trace
  only (no pour directly beneath the 50 Ω line on the same layer).
- VTT (0.675 V) is a narrow island under the DDR CA fan-out, not a plane.

## What the router will not do well, stated in advance

- **It will not respect keep-outs** unless they are board-level rules, so the RF
  and antenna regions rely on the placement (module and connector 2 mm apart,
  already enforced by the placement cost function) rather than on the router.
- **It will not length-match.** Freerouting has no matched-length constraint;
  the DQ/DQS targets above are achieved by the byte-lane-swap freedom plus
  post-route manual tuning, and the final report says how much of that was done.
- **It cannot route inside the 0.5 mm-pitch field** without the microvia
  capability, which is why the stackup is HDI and not standard 8-layer.

## Verification of the routing result

1. `kicad-cli pcb drc` unconnected count, quoted from the run **after** import.
2. Track count before vs after import (`ImportSpecctraSES` returning `True` is
   not evidence on its own).
3. `kicad-cli pcb export gerbers` + `export drill` succeed on the routed board.
4. `check_board.py` still reports 0 pads outside the outline — a routed board
   that grew a pad outside Edge.Cuts is a board the fab will reject.
