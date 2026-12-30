# Experimental MicroArch power repack V7

**NOT FOR FABRICATION OR RELEASE.** Canonical main remains at 286 opens and zero DRC errors. This branch is an incomplete, isolated design experiment; do not merge or manufacture it.

- Pinned main origin: 216bb48f39904db97d97216b6b376fff542900a9; parent is the separate source-correction branch commit 6461b49cf4b19903ca482940a080d86abf0892b2.
- Fixed 42×42 mm board, 76 provisional footprint transformations; 134 explicitly verified abandoned copper segments removed without loss of stationary connectivity across 44 nets.
- Corrected RK809 buck3 sense net U301.26 to VCC_DDR in schematic, generator and PCB. The local source itself remains unqualified.
- Two native relative VCC_DDR load-group closures and same-net WIFI_REG_ON reroute (five target DRC errors removed, all stationary groups retained). No high-speed reference guard overlap in the physical fragment check.
- Full native KiCad 10.0.8 diagnostic after refill: 388 opens, 637 errors, 484 warnings, 439 parity findings. Four known native existing-copper net reassignments remain and must be corrected before global routing or manufacturing acceptance. Missing physical footprints and electrical/fabrication qualification remain outstanding.
- Committed PCB is the exact raw pre-refill checkpoint (not a manufacturing output), retaining the original declared net identities rather than serializing known erroneous native reassignments. A native refill produces the diagnostic above. The canonical reference gate has not been relaxed.

Raw PCB SHA-256: 678982af06afcbd4314d0e084087a40c8ab97ad03c9e243bf5d8800a05bdeedc.
Native refilled diagnostic PCB SHA-256: 685033ade36a2f89bc58abccbc2a00fcba654ced12cde5961466715184db5404.
Native DRC report SHA-256: fe0876f81ab7a0ea7b474bda847acc4b4619d400d8a772f18493bc20669f3e4a.
