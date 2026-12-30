# Differential geometry review

Generate exact per-pair, warning-only skew constraints and the independent
inventory with:
```
/usr/bin/python3 generators/diff_pair_review.py kicad/small-board/small-board.kicad_pcb --rules kicad/small-board/small-board.kicad_dru --native-report path/to/native-drc.json > diff-pair-audit.json
```
Run native KiCad DRC after generation. These warnings are an additive design
review, not a substitute for normal clearance, width, or copper acceptance.
The JSON audit reports every actual polarity's track widths, layers, via spans,
pad count, copper length and native open markers. Copper sum is not a path
length: no equal-length conclusion can be made until endpoint topology and
via propagation delay are verified. All pairs remain HOLD for signoff.

Design goals: USB2 90 ohm / 0.15 mm internal skew, MIPI D-PHY 100 ohm /
0.10 mm internal skew, DDR3L 100 ohm differential / 0.10 mm provisional
review (not a vendor-published RK3562 limit), PCIe data 85 ohm / reference
clock 100 ohm / 0.127 mm generic provisional review. Impedance targets are
requirements, not calculated present impedance. The PCB lacks a serialized
stackup. Do not use the intended width table as an approved coupon stackup;
its outer reference-plane assumptions conflict with the signal-layer labels.
Existing MIPI/USB nominal class widths/gaps differ from documented design
intent. The generator intentionally does not override physical track width or
clearance rules. A qualified per-layer impedance solution, reference continuity,
via discontinuities, and actual manufacturer process evidence are mandatory.

General references: https://www.ti.com/lit/an/spraar7j/spraar7j.pdf (USB),
https://www.ti.com/lit/ds/symlink/dm505.pdf (MIPI),
https://www.ti.com/lit/an/snla426/snla426.pdf (PCIe),
https://docs.kicad.org/master/en/pcbnew/pcbnew.html (KiCad DRC).

The existing `generators/rules.py::write_dru` flow regenerates this review block
from the exact sibling PCB. It fails rather than overwriting rules when the
PCB is missing or the differential inventory is empty/incomplete. Regression:
`cd generators && python -m unittest -v test_diff_pair_review.py`.
