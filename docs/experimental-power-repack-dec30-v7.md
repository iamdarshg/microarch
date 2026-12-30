# Experimental MicroArch power repack V7

**NOT FOR FABRICATION OR RELEASE.** Canonical main remains at 286 opens and zero DRC errors. This branch is an incomplete, isolated design experiment; do not merge or manufacture it.

- Pinned main origin: 216bb48f39904db97d97216b6b376fff542900a9; parent is the separate source-correction branch commit 6461b49cf4b19903ca482940a080d86abf0892b2.
- Fixed 42×42 mm board, 76 provisional footprint transformations; 134 explicitly verified abandoned copper segments removed without loss of stationary connectivity across 44 nets.
- Corrected RK809 buck3 sense net U301.26 to VCC_DDR in schematic, generator and PCB. The local source itself remains unqualified.
- Two native relative VCC_DDR load-group closures and same-net WIFI_REG_ON reroute (five target DRC errors removed, all stationary groups retained). No high-speed reference guard overlap in the physical fragment check.
- Full native KiCad 10.0.8 diagnostic after refill: 388 opens, 627 errors, 485 warnings, 439 parity findings. Four known native existing-copper net reassignments remain and must be corrected before global routing or manufacturing acceptance. Missing physical footprints and electrical/fabrication qualification remain outstanding.
- Committed PCB is the exact raw pre-refill checkpoint (not a manufacturing output), retaining the original declared net identities rather than serializing known erroneous native reassignments. A native refill produces the diagnostic above. The canonical reference gate has not been relaxed.

Raw PCB SHA-256: 01428487f284af1d11962fc5b26c77a94249d0ca5d6d36d4693503fbc57eb11a.
Native refilled diagnostic PCB SHA-256: 44ada939cbcb44df3b517515b1a0156bfc9cbe611269572acd15e7a69189fabb.
Native DRC report SHA-256: 458fb51e8aa8af66418ca1ddf0ba364121d9009ac6d4b964493263c8eb25922f.

HaLow JTAG_TRST_N detour added in second experimental checkpoint: exact stationary group preservation, one same-span via relocation, two old segments replaced by seven new segments, adjacent reference fragment gate passed. Net ten fewer DRC errors in combined native report. This is not a release.
