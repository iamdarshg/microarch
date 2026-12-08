# MicroArch routing checkpoint, 2026-12-08

Review only: **538 unrouted connections, 0 layout errors, 0 shorts**.
The routed baseline had 632 unrouted connections; the pass closed 94.
Placement, board outline, and project settings were preserved. Windows and
Linux KiCad 10 fresh loads both reproduced the counts. The exact KiCad
ratsnest count is uncapped; the command-line report lists at most 499 opens.
Windows also reports 377 warnings, separate from these counts.

FreeRouting 2.6.0 wrote a partial output after its 30-minute limit.
Raw import reported 286 layout errors. Native post-processing restored 79
original microvias that SES had reclassified as buried and refilled the
unchanged ground-zone outlines. No DRC rule or existing exclusion was changed.

This is from the 322-footprint review lineage, not the 316-footprint canonical
project at the parent commit. The canonical PCB, schematic and fabrication
files are unchanged. Schematic parity with main and fabrication readiness are
not claimed.

Input board SHA-256: 78247e41c3a6b74952f1e10ea477f37ab8f13311981d20bb8bf7367483fa9a99
