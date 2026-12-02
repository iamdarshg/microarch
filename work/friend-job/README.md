# Route work order: microarch RK3562 board (8-layer HDI, 42 x 42 mm)

This is a self-contained job packet. Everything needed is in this directory; no
other repo state, no network access, no KiCad install required to *route*.

## What to route

`base.kicad_pcb` — the owner's final placement, already legally prepared:

| property | value |
|---|---|
| board | 42.00 x 42.00 mm, 1.60 mm, 8 copper layers |
| stackup | F.Cu / In1 / **In2 GND plane** / In3 / In4 / **In5 GND plane** / In6 / B.Cu |
| footprints | 322 |
| nets | 304 |
| DRC violations | **0** (project rules in `base.kicad_dru`) |
| unconnected items | **499** (this is the work) |
| zones | 2 GND planes already poured (In2, In5) |

`base.kicad_pro` and `base.kicad_dru` must stay beside the board with the same
stem. Copperline reads the `.dru` for clearance floors; if you rename the board,
rename the other two with it or the router will use default clearances and every
verdict becomes wrong.

## Build

Pure C++20, CMake 3.20+, **no third-party dependencies**:

```bash
git clone https://github.com/iamdarshg/copperline.git
cd copperline
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build -j
./build/router capabilities --json | head -40
```

If the build needs anything beyond cmake+ninja+a C++20 compiler, say so in the
issue — that is itself a bug worth filing.

## Run

```bash
./build/router route base.kicad_pcb \
    --seed 11 --threads 8 \
    --output routed.kicad_pcb --report report.json \
    --no-board-echo --timeout 14400
```

Notes that cost us time on this board, so you do not have to rediscover them:

- **`--threads` 8 is a starting point; you have RAM, we do not.** Our ceiling is
  1.2 GB total per process on the design machine, so we have only completed runs
  at `--threads 2` (peak RSS 468 MB, 2390 s) and `--threads 4`. A 600 MB ceiling
  was reached and the run was killed at 663 MB after 501 s with **no output
  written** — the router writes the board and report only at the end, so a kill
  costs the whole run. Please pick `--threads` from your measured RSS, and report
  the peak.
- `--help` is rejected (`router: error: unknown flag: --help`). Use
  `router capabilities --json` and the README.
- Import prints `router: import: thru-hole pads fanned to every copper layer (one
  terminal each)`. This board has through-hole headers (J1301 debug, J402
  battery, J401 USB-C shield) plus 386 laser microvias. If that fan-out is
  inflating the terminal count (1783 terminals for 304 nets) and costing
  completion, that is a finding worth its own issue.

## What we measured here (baseline, so you can tell improvement from noise)

`--threads 2 --seed 7 --timeout 2400` against the same placement **before** the
planes were poured:

```
route: INCOMPLETE (93/1783 terminals, 159/1248 tasks, 284 vias, 2720.07mm,
       2826085 expansions, 2387463ms, 45 epochs, 2/2 workers,
       hash 75a91f769a78fa2d)
input_legal true, input_violation_count 0, plane_access []
failures 1089: unattempted 978, escape_infeasible 63, unreachable 42, conflict 6
```

`plane_access: []` was the headline: In2/In5 held no zones, so no GND terminal had
a plane to reach. That is why the planes are poured in `base.kicad_pcb` and why
this packet is a fairer test than the numbers above.

## Deliverables

1. `routed.kicad_pcb`, and `report.json` beside it.
2. Peak RSS, wall time, `--threads`, seed.
3. `./build/router verify routed.kicad_pcb --json` output, if that subcommand
   applies to a KiCad board.
4. Anything that looks like a router defect (not a board problem): the
   failure reason per net is in `report.json` under `failures`, and we already
   have one open issue (#59, "two-island joins with copper on both sides"). File
   new ones rather than folding them into this issue, and link them here.

## What is NOT yours to fix

Placement, the schematic, the BOM, the battery-charging defect and the fab
package are all ours and are being handled separately. If a route fails because a
part sits somewhere impossible, report the pad/net and we will move the part.