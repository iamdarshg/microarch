# MicroArch routing review, Dec 9 IST

Native KiCad 10.0.8: **426 opens** (283 signal, 135 power/reference, 8 ground); zero layout errors and 510 warnings. This checkpoint connects camera connector J1001.21 to pull-up R1003.2 on CAM_SDA; the SoC leg remains open. Route length 26.44 mm. It adds 18 tracks and two F.Cu–In1.Cu laser blind microvias (0.102 mm drill, 0.300 mm pad). No existing copper, placement, board outline or project rules changed. No new traces on either dedicated ground plane or under the USB-C keepout.

The added geometry passed the native checks and a separate PCBWay geometry overlay; existing issues are not implied to pass. The documented 0.100 mm outer dielectric fits [PCBWay’s published HDI window](https://www.pcbway.com/hdi-pcb.html), but the supplier has not approved this exact stack or release. Review checkpoint only; canonical PCB unchanged and not ready for fabrication.

PCB SHA-256: `0422165f797794209da79d86dc053bcb446c5cf2c6dd08f485d8f7585e10f864`
