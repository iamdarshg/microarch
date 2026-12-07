# MicroArch review checkpoint: 18 layout errors

Not for fabrication. Canonical design and fabrication files are unchanged.

- 42 × 42 mm board; 1,078 unconnected items (uncapped connectivity audit).
- KiCad 10 reports 18 layout errors, all plated holes inside footprint courtyards. No reported shorts, edge, copper clearance, or via dimensional errors. Warnings remain.
- This copy uses a 0.10 mm default copper clearance. The 28 affected F.Cu–In2.Cu blind GND vias were resized to 0.31 mm pad / 0.15 mm drill without moving or reconnecting them.
- The selected fabricator still needs to qualify the exact stackup and via recipe.

## Latest connector-placement routing checkpoint
The board and project in this folder supersede the 18-error snapshot; the older JSON files document the previous snapshot. Latest KiCad DRC: zero unexcluded layout errors and at least 499 opens (report cap). Five exact mechanical exceptions: four USB-C anchor-hole courtyard markers and C302/C408 courtyard overlap. Assembly fit is not verified. This is not a fabrication release.
Board SHA-256: CE2F8A67BE02A55DE4CD1E4BC5EF250DC8BE43407E5012A6CE25903DCB348746.

## Validated partial Copperline route
Imported only signal/power track groups that close real connections. Native KiCad connectivity: 1080 -> 1057 unconnected. Native error-only DRC: zero unexcluded layout errors; the existing five mechanical exceptions remain. Raw Copperline export was not promoted. This is not a fabrication release.
