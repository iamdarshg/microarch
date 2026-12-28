# Tools: current-based track sizing and Manhattan check

`tools/pcb_optimize.py` audits a KiCad board for (a) trace widths that cannot
carry their rail current and (b) traces that are not on the 45/90 degree grid,
then applies the safe subset of fixes.

## Interpreter

The tool imports `pcbnew`, so it must run under a KiCad-bundled Python whose
version matches the board file. A board saved by KiCad 10 cannot be loaded by
the KiCad 9 module (`LoadBoard` returns `None`).

```
"C:\Users\Darsh Gupta\AppData\Local\Programs\KiCad\10.0\bin\python.exe"
```

## Usage

Audit only (no writes):

```
python tools\pcb_optimize.py --board <board.kicad_pcb> --report
```

Preview the rail-widening plan, then apply it:

```
python tools\pcb_optimize.py --board <board.kicad_pcb> --apply-current
python tools\pcb_optimize.py --board <board.kicad_pcb> --apply-current --write
```

Angle check (dry run by default):

```
python tools\pcb_optimize.py --board <board.kicad_pcb> --apply-angle
```

## Model

| Item | Value | Source |
|---|---|---|
| Temperature rise | 15 degC | project choice |
| Copper thickness | 35 um (1 oz) every layer | `docs/stackup-and-impedance.md` |
| k external / internal | 0.048 / 0.024 | IPC-2221 |
| Fab min trace / space | 0.065 / 0.065 mm | PCBWay HDI page |
| Practical track cap | 0.30 mm | measured: 0.60 mm caused 141 shorts |

Per-rail currents live in `RAIL_CURRENT_A` in the tool. Reference, pull-up and
sense taps (`*_REF`, `*_PGOOD`, `*_SENSE`, ...) are sized for
`SOFT_CURRENT_FLOOR_A` rather than the whole rail, because they carry a branch
current, not the trunk.

## What it refuses to do

- Widen a track past `MAX_PRACTICAL_TRACK_MM`; above that it reports
  `PLANE REQUIRED` and leaves the copper alone.
- Widen a track when the pre-screen finds a new collision at the wider width;
  those are reported as `BLOCKED BY NEIGHBOURS`.
- Narrow any rail track.

## Tests

```
"C:\Users\Darsh Gupta\AppData\Local\Programs\KiCad\10.0\bin\python.exe" tests\run_tests.py
```

`tests/run_tests.py` is a zero-dependency runner because pytest is not
installed in the KiCad Python.
