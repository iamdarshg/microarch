# L401 charger inductor: reference footprint, not approved placement

The exact run7 board uses an 0805 L401 between SW_CHG and VSYS. The current schematic calls it “2.2uH 3A”; the baseline priced BOM instead resolved to CMI201209U2R2KT / C1043, a [50 mA chip](https://datasheet.lcsc.com/lcsc/2410121225_FH-CMP201209XE100KT_C1322423.pdf#page=8). **Do not order or populate that line.**

[TI's BQ25895 evaluation-module BOM](https://www.ti.com/lit/ug/sluuba2b/sluuba2b.pdf#page=29) uses Vishay IHLP2020BZER1R0M11 (1.0 µH). [Vishay drawing 34261](https://www.vishay.com/docs/34261/ihlp-2020bz-11.pdf#page=1) gives 18.1 mΩ maximum DCR at 25 °C, 7.0 A typical at 20% inductance drop and 7.5 A typical at 40 °C rise. The rendered minimum pad diagram gives 6.756 mm outer-to-outer span, 2.946 mm pad gap and 2.790 mm pad height. The derived footprint uses two 1.905 × 2.790 mm lands at ±2.4255 mm (4.851 mm pitch), with a 7.256 × 5.934 mm courtyard; it does not change the library table, active schematic or PCB. The priced BOM and generator now hold L401 without marking it DNP or silently pricing a substitute.

**Mechanical gate:** On run7 (Git blob 092292956a7c2570ca01e480c9e21d30e7185846), the Vishay envelope extends at least 0.697 mm beyond the permissive board bounding rectangle at the existing L401 position with no added clearance; rotating 90° worsens that to 1.358 mm. With a 0.25 mm allowance, a same-side screen using the union of existing courtyard and copper-pad bounding boxes on a 0.20 mm grid within 8 mm of U402 returned no candidate centers on either side at 0° or 90°. The tool is conservative and not exhaustive. It does not verify enclosure, routed copper, paste, power loss, temperature, or signal integrity.

Reproduce on Linux with KiCad's Python API, using the historical pre-DNP run7 blob rather than the current working copy. Later metadata-only edits can change the file hash without changing geometry.

```sh
review_dir="$(mktemp -d)"
git cat-file blob 092292956a7c2570ca01e480c9e21d30e7185846 > "$review_dir/run7-baseline.kicad_pcb"
/usr/bin/python3 engineering/check_l401_run7_fit.py "$review_dir/run7-baseline.kicad_pcb"
```

The script verifies the normalized LF SHA-256 of that baseline; LF or CRLF checkouts of that same blob are accepted. The reported clearance test was rerun with native KiCad's Python API.

Next: move the charger, inductor and associated capacitors as one cluster. Validate the actual charge/boost profile against the [BQ25895 datasheet](https://www.ti.com/lit/ds/symlink/bq25895.pdf#page=50), then update schematic properties and the purchasing list together with the routed board and matched native checks. The 1.0 µH reference choice is not a fitted-board qualification, stocking claim, or permission to order.
