## Correction: the coordinate frames DO agree — my earlier warning was wrong

Following the note in your comment about `src/kicad.cpp` subtracting the
Edge.Cuts origin on import, I checked whether the emitted copper is in the
source frame. My first check compared **footprint origins** and concluded the
frames differ:

```
common footprints: 322, with a position difference > 0.001 mm: 318
  dx range -8.250 .. 9.750   dy range -6.000 .. 7.250
```

That conclusion was wrong, and the way it was wrong is worth recording because
it would have thrown away a usable route. A footprint origin is a free choice:
your writer rewrites it, and the rotated parts make it obvious — `C102` went
from 180° to 0° and `U201` from 90° to 0° while **their pads did not move at
all**.

Comparing the thing copper actually connects to — pad coordinates per (ref, pad
number) — the frames are identical:

```
A base.kicad_pcb: 1871 numbered pad positions
B route-run7.kicad_pcb: 1720 numbered pad positions
common (ref, pad): 1600   only in A: 271   only in B: 120
pads that moved more than 0.002 mm: 0
```

So a name-based transplant onto the source land pattern is coordinate-correct,
and no inverse transform is needed for pads that exist in both files. The 271
"only in A" are the netless pads (issue #65); the 120 "only in B" are the
per-layer PTH fan-out.

## What this does to the earlier attribution

I previously reported that 47 of 398 short items sit inside a dropped netless
pad and framed that as ~12 % of the shorts. That attribution stands as an
observation, but it cannot be used to compare runs, because kicad-cli caps this
rule: both the router's own output and the transplant report ~200 rows and the
cap hides the difference.

Measured, same rules, same stem:

```
route-run7.kicad_pcb    (your output)          2382 violations, 1212 errors, 394 unconnected
route7-on-base.kicad_pcb (copper transplanted) 1911 violations, 1199 errors, 383 unconnected
```

The transplant is *better* on every count — expected, since it restores 151 pads
that your writer dropped, which is where the `padstack` / `drill_out_of_range`
rows come from. **The shorts are in the route, not in the transplant**, which
puts them squarely in #59/#64 territory rather than here.

## Which is why the current run changes the input instead

Rather than keep transplanting, I gave each of the 256 netless pads a unique net
(`OBS_<ref>_<pad>`) so the router sees them as plain obstacles with zero
connectivity requirement. That is not an electrical change — tying 256
mechanical/shield/no-connect pads to GND would be — and it means the route is
planned against the real pad geometry, so the writer's pad-dropping cannot
mislead it. If that run's shorts drop substantially, it confirms the dropped
pads were steering corners through occupied space; if they do not, the pads were
never the mechanism and only the writer defect (#65) remains to fix.

Full board if useful: `work/run7/base-obs.kicad_pcb` on `iamdarshg/microarch`
(private; say the word and I will mirror it somewhere public).