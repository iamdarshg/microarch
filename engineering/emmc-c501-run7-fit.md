# Run7 eMMC VDDI placement screen

Evidence for current main `760a2c609ff2`, exact run7 blob `bb801a50829ae0f2a7aa8cd41285eca7ff0ff547` (RF DNP-only update). This is a placement screen, not a routed candidate.

- Samsung eMMC U501 is on B.Cu. Its C2 ball (VDDI, internal controller regulator) is at (31.25, 21.75) mm. The dedicated 1 µF C501 is on F.Cu. Its VDDI pad is at (17.94, 18.26) mm: **13.760 mm** away in projection. The existing branch reaches it through two through-vias and multiple inner-layer segments. Do not infer transient performance from projected distance alone.
- The exact existing C501 courtyard was checked on a 0.20 mm grid within 6 mm of C2, four right-angle orientations, with 0.20 mm screening allowance. Zero drop-in positions on either side even before routing vias. The edge-only positive control admitted 11,284 poses per side.
- One promising top-side repacking target is C501 center `(30.05, 23.95) mm`, `180°`, nominal VDDI pad `(30.825, 23.95) mm` (**2.241 mm** projected). It overlaps C502's footprint envelope, which is also an eMMC bypass cap. This means move the pair as a cluster and validate both loops, not remove C502, inherit undersized vias, or force duplicate copper. The screen uses conservative bounding boxes; it does not validate other tracks, manufactured drills, signal integrity, or physical clearance at the proposed target.

`/usr/bin/python3 engineering/check_emmc_c501_run7_fit.py work/run7/route7-on-base.kicad_pcb` reproduces the static result in KiCad's Python API. Main, original routing, schematic and BOM are untouched. No Copperline run or fabrication approval.
