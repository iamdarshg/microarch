## Release hold CLOSED

Both halves are in and verified from the assembled netlist.

**1. The dangerous state is unreachable.** `R405` is marked do-not-populate
(`kicad/small-board/04_power.kicad_sch`, commit `715dcc1`). The BQ25895 resets
with `CHG_CONFIG = 1` and `ICHG = 2048 mA`; the datasheet says `CE` "contains an
internal pull-up to maintain default high logic" and that charging needs
"`CHG_CONFIG = 1` and CE pin = Low". With R405 unfitted, CE is high at
power-up, so no power-up and no firmware can start a 2.56 C charge.

**2. Charging is still possible.** `CE` is now driven by SoC `GPIO0_A3`
(ball `AF22`, commit `ff5e739`). Verified from the netlist:

```
CHG_CE   R405.1
CHG_CE   U1.AF22
CHG_CE   U402.9
```

one net, three nodes. `AF22` is `_u` (reset pulled **up**), so CE starts high
and firmware drives it low **after** writing `ICHG` and `ITERM` — the ordering
the datasheet requires, because CE low is what starts the charge.

**Why AF22 and not another free GPIO:** it is drawn in symbol unit 11, which
sheet 01 already places, so the pad exists on the board today and no land
pattern changes. It is in `GPIO0 = PMUIO0 = 3.3 V`, the same domain as the
charger's other logic. And its `_u` suffix is the safe direction; a `_d` ball
would have started charging at reset.

**Board consequence:** one added net. `CHG_CE` reaches `U1.AF22` as well as
`U402.9` and `R405.1`, so one track has to be routed. Nothing moves, no part is
added, and the BOM is unchanged at INR 7,904.

**Fixed alongside:** the BOM export used the literal field name `DNP` instead of
`${DNP}`, so every DNP column had been empty and R405 would have been ordered
and fitted. Grouping now uses `${DNP}` so one part can be DNP without dragging
its 34 same-value neighbours into the flag (`bom/bom-kicad.csv`).

**One trap worth recording:** the first attempt did NOT merge. Sheets 01 and 04
each drew a *local* label, and local labels are per-sheet, so the netlist showed
three one-node nets that merely shared a spelling. Both project-wide post-passes
(`renumber_power_refs.py`, `fix_cross_sheet_labels.py`) must run after **any**
single-sheet regeneration, not only after a full rebuild. `verify_project.py`
now passes with 0 single-node nets.

Still true and not fixed by this: the cell's own NTC is on a flying lead to
`R420` because a 2-pin JST cannot carry it — fit that thermistor, or the charger
reads "too cold" and suspends. And do not attach a cell to any board built from
a commit before `715dcc1`.
