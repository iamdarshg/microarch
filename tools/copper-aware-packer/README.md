# Copper-aware joint placement planner (experimental)

This is a read-only planning tool for an already placed standalone computer PCB. It does not route copper or regenerate the board. It checks the exact user-specified board hash and canonical copper hash, refuses automatically relocating any SMD already physically connected to retained same-net pads or tracks, and fails closed on unknown added copper identities and drilled footprints. Body courtyards and actual pad envelopes are decomposed into occupied rectangles, far-side drill shadows are reserved, native pad shapes are tested against retained actual copper, and projected adjacent high-speed copper has a conservative preflight keepout. This is not an impedance, power or fabrication guarantee.

The bounded deterministic joint search uses minimum remaining values, bitmask forward checking and optional hard pad-to-pad distance bounds; it never represents a partial assignment as success. Beam limits are explicitly reported. A failed bounded search is not proof of global physical infeasibility.

Usage with KiCad's Python (`pcbnew`, NumPy):

```
python native_joint_packer.py existing.kicad_pcb canonical.kicad_pcb config.json result.json
python -m unittest -v test_native_joint_packer.py
```

`config-published-wip.json` pins the actual experimental V7 raw board SHA 01428487... and exact main board SHA 45a913da... together with the 19 explicitly approved experimental track additions. It screens a real USB sense-divider relocation; source-anchor distances are constraints on geometry, not a claim of qualified host operation. The example's initial native run failed closed because the actual speaker connector's land occupies the apparent free space. The larger live beam search separately found four Wi-Fi support positions, but native reference projection rejected that set; a three-part subset was re-screened and passed adjacent reference projection while native errors fell from 642 to 639 with 390 opens unchanged. Neither is accepted as routed or manufacturing-ready. Always run independent full-board native DRC, pad/net identity, plane/contact/topology, reference projection and electrical source checks before any move or copper adoption.
