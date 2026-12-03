# Charger release hold

**OPEN: do not fabricate this revision or connect a Li-ion cell.** The current BOM marks R405 do-not-populate. That is not a validated charger disable and does not lift the hold.

[BQ25895 datasheet, SLUSC88C](https://www.ti.com/lit/ds/symlink/bq25895.pdf#page=4), Table 6-1: CE (pin 9) is active-low and must be pulled to a defined high or low state. The internal pull-up described on the next page belongs to QON (pin 12), not CE. Table 8-4 gives a 2.048 A default current setting when charging is enabled. On an 800 mAh pack this setting corresponds to 2.56 C; it is not a measured cell current.

The schematic places R405 between CE and ground. The current BOM excludes it, which does not establish CE high. Do not treat an unpopulated resistor, input current limiting or firmware programming alone as a guaranteed safe startup state. Do not bridge R405 to enable charging during bring-up.

## Release evidence required

- Implement a hardware-defined charge-disabled state before firmware runs. Confirm safe behavior at power-up, host absent/reset and charger watchdog reset.
- Confirm the pack manufacturer's charge current, voltage, temperature limits and termination policy. A qualified reviewer must verify the exact assembly on suitable bench equipment without a real cell.
- Publish matching schematic, PCB, BOM, placement and manufacturing outputs from the same revision. Clear the separate routing and export-integrity holds before release.

This document changes no electrical design or assembly data.

## Independent review of main f8eeabb68

- The GPIO-to-CE change is present in the generator and `work/root.net`, but the committed SoC sheet, power sheet and PCB are unchanged. A netlist assertion is not source-to-assembly continuity. The charger watchdog can revert the current setting with the host GPIO still low; validate that fault case independently.
- C404’s second terminal is on GND in the current generator and the routed board. [TI Table 6-1](https://www.ti.com/lit/ds/symlink/bq25895.pdf#page=5) specifies a 47 nF bootstrap capacitor between BTST and SW. The BOM for R420 maps to a fixed 10 kΩ part despite its NTC description. The existing centroid also lists R405 despite the DNP BOM. Do not use these files as a release package.
- Independent KiCad 10.0.8 check of work/run7/route7-on-base.kicad_pcb (blob 092292956a7c2570ca01e480c9e21d30e7185846) with the matching project/rules found 1,894 DRC rows (1,182 errors), 383 unrouted connections; 140 of the open reports mention GND. On that artifact U402 is on the back, C404/C405 and C409 on the front. The nearest U402 pad distances to those parts are 16.3, 27.3 and 25.1 mm respectively. These are straight-line distances rather than loop areas. The open return connections prevent meaningful sign-off on loop area or noise. Re-place local power components and review their forward and return paths after source and routing are corrected.

## Board-temperature sensing requirement

The selected pack has no built-in temperature sensor. Add a separate board-temperature sensor such as [TI TMP112](https://www.ti.com/product/TMP112), thermally coupled to the charger/PMIC hotspot and kept out of the switching-node copper. Integrate telemetry and an overtemperature alert; verify the bus, supply and alert behavior on the final revision. If relied on for safety, the shutdown must not depend only on the application processor running. This measures the PCB, not the cell, and must not stand in for cell-temperature protection. Keep charging disabled and do not connect a cell until a supported pack-temperature protection method is specified and validated.
