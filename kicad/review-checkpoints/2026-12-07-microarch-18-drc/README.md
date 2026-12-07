# MicroArch review checkpoint: 18 layout errors

Not for fabrication. Canonical design and fabrication files are unchanged.

- 42 × 42 mm board; 1,078 unconnected items (uncapped connectivity audit).
- KiCad 10 reports 18 layout errors, all plated holes inside footprint courtyards. No reported shorts, edge, copper clearance, or via dimensional errors. Warnings remain.
- This copy uses a 0.10 mm default copper clearance. The 28 affected F.Cu–In2.Cu blind GND vias were resized to 0.31 mm pad / 0.15 mm drill without moving or reconnecting them.
- The selected fabricator still needs to qualify the exact stackup and via recipe.
