# Charger release hold

**OPEN: do not fabricate this revision or connect a Li-ion cell.** The current BOM marks R405 do-not-populate. That is not a validated charger disable and does not lift the hold.

[BQ25895 datasheet, SLUSC88C](https://www.ti.com/lit/ds/symlink/bq25895.pdf#page=4), Table 6-1: CE (pin 9) is active-low and must be pulled to a defined high or low state. The internal pull-up described on the next page belongs to QON (pin 12), not CE. Table 8-4 gives a 2.048 A default current setting when charging is enabled. On an 800 mAh pack this setting corresponds to 2.56 C; it is not a measured cell current.

The schematic places R405 between CE and ground. The current BOM excludes it, which does not establish CE high. Do not treat an unpopulated resistor, input current limiting or firmware programming alone as a guaranteed safe startup state. Do not bridge R405 to enable charging during bring-up.

## Release evidence required

- Implement a hardware-defined charge-disabled state before firmware runs. Confirm safe behavior at power-up, host absent/reset and charger watchdog reset.
- Confirm the pack manufacturer's charge current, voltage, temperature limits and termination policy. A qualified reviewer must verify the exact assembly on suitable bench equipment without a real cell.
- Publish matching schematic, PCB, BOM, placement and manufacturing outputs from the same revision. Clear the separate routing and export-integrity holds before release.

This document changes no electrical design or assembly data.
