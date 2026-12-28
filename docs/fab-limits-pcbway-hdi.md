# PCBWay HDI fabrication limits

Reference for the numbers used by `tools/pcb_optimize.py` and by the
`docs/stackup-and-impedance.md` impedance targets.

**Source:** PCBWay HDI PCB service capability table —
<https://www.pcbway.com/hdi-pcb.html> (retrieved 2026-12-28).

> These are the manufacturer's published figures. They are not a quotation
> for this board; the HDI build-up, via spans and stackup still need a
> process approval before release (see `pcbway-release-gate-ledger.md`).

## Limits

| Feature | Capability |
|---|---|
| Via types | Blind, buried, through-hole |
| HDI builds | 1+N+1 … 6+N+6 (≥6 orders require evaluation) |
| Layer count | Up to 60 (evaluation above 30) |
| **Min trace / spacing** | **0.065 mm / 0.065 mm** |
| Copper weight (finished) | 18 µm – 70 µm |
| PCB thickness | 0.1 – 8.0 mm |
| Min mechanical drilling | 0.15 mm |
| **Min laser drilling** | **Standard 4 mil (0.1016 mm)**; 3 mil (0.0762 mm) requires evaluation |
| Max laser drilling | 8 mil, with dielectric thickness ≤ 0.15 mm |
| Min controlled-depth drilling | PTH 0.15 mm, NPTH 0.25 mm |
| Aspect ratio | Max 14:1 (evaluate if greater) |
| Min solder mask bridge | 4 mil green, 5 mil other colours (≤ 1 oz) |
| Resin-filled via diameter | 0.254 – 6.5 mm |

## How this board maps onto those limits

| Item | Board value | Verdict |
|---|---|---|
| Thinnest trace | 0.090 mm | 1.4× above the 0.065 mm floor |
| Microvia (laser) | 0.10 mm drill / 0.20 mm pad | matches the standard 4 mil process |
| Through via | 0.45 mm pad / 0.20–0.25 mm drill | above the 0.15 mm mechanical floor |
| Layers / thickness | 8 layers, 1.60 mm | inside the listed range |

## Trace width from current (IPC-2221)

The width of a current-carrying trace is not set by the fab floor: it is set
by how much heat the copper can shed. IPC-2221 gives

```
I = k · ΔT^0.44 · A^0.725
```

with `k = 0.048` for external layers, `k = 0.024` for internal layers,
`A` in mils². Solved for area:

```
A = ( I / (k · ΔT^0.44) ) ^ (1 / 0.725)
```

Worked values at **ΔT = 10 °C on 1 oz (35 µm) external copper**:

| Current | Area (mil²) | Width |
|---|---|---|
| 1 A | 16.3 | 0.30 mm |
| 2 A | 42.4 | 0.78 mm |
| 3 A | 74.2 | 1.37 mm |

Internal layers need ≈2.6× the cross-section (`2^(1/0.725)`) for the same
current and rise, because `k` halves.

The tool uses **ΔT = 15 °C**, which relaxes the width by a factor of
`(15/10)^0.44 ≈ 1.18`, and 35 µm copper on all eight layers per
`docs/stackup-and-impedance.md`.

## Why wide rails on this board become planes, not tracks

A 3 A rail at 15 °C rise needs ≈2.8 mm of internal copper. On a 42 × 42 mm
board threaded between 0.5 mm-pitch BGA escapes, a 2.8 mm track cannot exist.
Widening every rail segment toward its IPC requirement was measured to
produce 141 shorts and 499 clearance violations.

The practical ceiling measured on this board is **0.30 mm**: at that width the
re-sized copper adds **zero** new shorts and reduces clearance findings from
39 to 7. Anything that genuinely needs more must be delivered as a copper
plane or polygon on a spare layer, not as a track.
