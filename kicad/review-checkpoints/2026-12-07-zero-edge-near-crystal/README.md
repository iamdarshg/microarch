# MicroArch placement review: 42 × 42 mm

**Review checkpoint only. Do not fabricate.** The canonical layout, schematic and fab files are unchanged.

This is the C409/C413 cap-swap board with C331 placed near the PMIC oscillator, on the right of L401, approximately 1.55 mm straight-line from the PMIC pin. R724 is on the left. C414/C415 were shifted inward, and J1201/R607 shifted together. The oscillator path is not yet routed or validated.

KiCad verification: 1,045 actual unrouted connections (connectivity engine, uncapped); 0 board-edge clearance errors; 23 short markers; 1,336 reported DRC errors and 236 warnings. Some rule categories are capped. Project rules were not waived. Shorts and manufacturability remain open.

PCB SHA-256: 63C11382A91790FBBB8C572E4B0093D06F50FB510DCD5CAB18180E680B33826D
Project SHA-256: 7EE4A5971E49C4C19F84662E9D7C6188B71A9CA3F40AF44B8E3A8E3442C8C587
