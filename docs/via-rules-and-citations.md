# Via rules: manufacturer citation and the exact diff

Scope: the eight KiCad net classes on the 8-layer, 1.60 mm RK3562 board. This
records where each number comes from, what the board used to declare, and the
minimal change. It does not assert anything about routing completeness.

## 1. Primary citations

All from JLCPCB, the shop this board is costed against. PCBWay was tried first
and is not citable from here: `pcbway.com/pcb_prototype/PCB_manufacturing_capabilities.html`
and `.../PCB_Manufacturing_Capability.html` both returned HTTP 200 with an
**empty body**.

| # | Source | Quoted requirement |
|---|---|---|
| Q6 | `https://jlcpcb.com/help/article/hdi-pcb-capabilities-faq` (updated 2026-11-09) | "The aspect ratio for mechanical buried vias and through vias must be <= 16:1. We can process HDI boards up to 2.4 mm thick, with a corresponding minimum through-hole size of 0.15 mm." |
| Q5 | same page | "The depth-to-diameter ratio of the blind via must be <= 1:1, meaning the drill hole depth cannot exceed twice the diameter." |
| Q9 | same page | "The annular ring of blind/buried vias must be >= 0.075 mm." |
| Q9 | same page | Different-net hole-edge-to-hole-edge spacing >= 0.24 mm. |
| RIGID | `https://jlcpcb.com/capabilities/pcb-capabilities` (HDI row) | Blind via **0.075–0.15 mm** laser drilled; dielectric **0.05–0.127 mm**; buried via 0.15–0.55 mm mechanical, 0.10 mm only with dielectric <= 1.0 mm; min trace/space 3 mil. |
| RIGID | same page | Through-hole pad >= hole + 0.10 mm; blind-via pad >= hole + 0.15 mm. |
| IMP | `https://jlcpcb.com/impedance` | Stackup family and 3313 prepreg 0.09940 mm; this board is the JLC04161H-3313 class already in `docs/stackup-and-impedance.md`. |

These are encoded once, as pure functions, in `generators/fab_rules.py`.

## 2. What the board declared, and why it was wrong

`kicad/small-board/base.kicad_pro` -> `net_settings.classes` carried, for all
eight classes, `via_diameter 0.2 / via_drill 0.1`. In KiCad that pair is the
**through** via. On a 1.60 mm board it is 16:1 and a 0.100 mm drill, and a laser
cannot drill the whole board.

Two consequences, and it is worth separating them because only one is a rule
violation:

- **0.100 mm through drill violates Q6's 0.15 mm minimum.** This is a hard
  violation regardless of aspect.
- **16:1 aspect does NOT violate Q6** — 16:1 is the cited *ceiling*.

My first pass asserted `MAX_ASPECT = 10.0` and a 0.14 mm laser depth and
reported "7 of 8 classes unbuildable, aspect too high". Both numbers were
guesses. The commit message `ec713b5` carried that wrong headline. The defect is
real but the stated reason was not.

A second, separate defect surfaced only after the aspect was fixed: the laser
capture pad. `MICROVIA` was `(0.20, 0.10)`, which is a 0.050 mm annular ring,
below the Q9 minimum of 0.075. Correct pair is pad >= hole + 0.15, i.e.
**0.25 / 0.10**.

## 3. The diff

`generators/rules.py`:

```diff
-CLASSES = [("Default", 0.089, 0.10, 0.20, 0.10, "..."),   # and 7 more, all
-            ("Power",   0.089, 0.30, 0.45, 0.20, "..."),   # 0.20/0.10 except
-            ...                                            # Power
+CLASSES = [("Default", 0.089, 0.10, 0.45, 0.20, "..."),   # all eight now
+            ("Power",   0.089, 0.30, 0.45, 0.20, "..."),   # 0.45/0.20 = 8:1
+            ...]
+
+MICROVIA = {k: (0.25, 0.10) for k in (...eight names...)}
+MIN_THROUGH_DRILL = 0.20
```

Effect on each class, through pair only; the laser pair is 0.25/0.10 everywhere.

| class | before | aspect | after | aspect | verdict |
|---|---|---|---|---|---|
| Default | 0.200 / 0.100 | 16.00 | 0.450 / 0.200 | 8.00 | ok |
| Fine | 0.200 / 0.100 | 16.00 | 0.450 / 0.200 | 8.00 | ok |
| Power | 0.450 / 0.200 | 8.00 | 0.450 / 0.200 | 8.00 | unchanged |
| DDR | 0.200 / 0.100 | 16.00 | 0.450 / 0.200 | 8.00 | ok |
| MIPI | 0.250 / 0.120 | 13.33 | 0.450 / 0.200 | 8.00 | ok |
| USB | 0.300 / 0.150 | 10.67 | 0.450 / 0.200 | 8.00 | ok |
| RF50 | 0.300 / 0.150 | 10.67 | 0.450 / 0.200 | 8.00 | ok |
| RF900 | 0.300 / 0.150 | 10.67 | 0.450 / 0.200 | 8.00 | ok |

0.450/0.200 gives a 0.125 mm annular ring, above the 0.10 mm through-via minimum,
and 8:1 is the standard tier rather than a premium one, so the quote does not
depend on a special process.

The laser pair stays at a 1:1 depth:diameter — 0.100 mm hole across the 0.100 mm
outer dielectric is exactly Q5's limit and is JLCPCB's documented default laser
size. 0.25 mm is chosen because it is also the RK3562's own BGA pad, so the
microvia lands in a pad the land pattern already draws.

## 4. Writers that had to learn the pair

Four files write net classes and were written by copying each other. Setting the
pair in one lets a rebuild silently revert another:

`generators/apply_rules.py`, `generators/pcb_api.py`,
`generators/rebuild_netclasses.py`, `generators/netclasses_to_pro.py`.

A second path wrote the floor independently: `generators/rules.py:241` inside
`write_board_settings()`, which the DSN-export route calls while the netclass
block runs at build time. Both now use `MIN_THROUGH_DRILL`.

Two KiCad attribute names were invented in the first attempt and failed only at
runtime: `m_MinMicroViaDia` does not exist (`AttributeError` on
`BOARD_DESIGN_SETTINGS`). The real names are `m_MicroViasMinSize` and
`m_MicroViasMinDrill`.

## 5. Verification

- `generators/test_via_declared.py` — reads `CLASSES` and `MICROVIA` out of
  `rules.py` as text, so it checks what ships rather than a copy; compares them
  against `fab_rules`. `generators/test_via_aspect.py` is now a forwarder to it,
  so the old command still works but there is one authority. Both print
  `PASS: every declared via is inside the cited fabricator capability`.
- Negative control: the same tool run against the shipped board
  `kicad/small-board/small-board.kicad_pcb` still reports
  `FAIL: 9 class(es) declare a via the cited fabricator will refuse`
  (`Default/DDR/Fine through 0.200/0.100`, `MIPI 0.250/0.120`). A test that cannot
  fail on the known-bad board proves nothing, so this is checked every run.
- `generators/fab_rules.judge()` negative controls, printed above: 0.100 mm
  through rejected; `In5->In6` rejected (no core crossing); `F->In6` rejected
  (skip via must be stacked legs); `In3->In4` 0.100 accepted as the extreme
  buried case.
- On a real board: `generators/apply_rules.py work/base-ringfix.kicad_pcb` ->
  `net classes re-applied to 311 nets`, and
  `generators/via_rules_effective.py` reads back
  `Default 0.45/0.2 8.00 0.25/0.1 1.00` for all eight classes with
  `distinct through drills: [0.2, 0.3]`.

## 6. Caveats

- **This closes the declared-rule defect only.** `generators/test_via_legal.py`
  measured 113 illegal vias already placed on the shipped board (76 `GND`, the
  rest mostly MIPI lane vias). Those are physical vias, not declarations, and
  `generators/fix_via_spans.py` was measured at 75 clean / 19 tight / 19 shorted
  of 113. Converting the 75 clean is not done here.
- **Copperline does not model microvias.** `src/dsn.cpp` warns
  "blind/buried/micro spans are not modeled; parsed and recorded" and
  `src/ipc2581.cpp:490` warns microvias are ignored, so every via the router
  emits is a through via. Injecting a microvia padstack into the DSN has no
  effect on what it routes.
- **The through-via aspect limit is not what constrains this board.** At 0.5 mm
  BGA pitch the escape needs a via inside the pad, and a through via's 0.45 mm
  land plus clearance does not fit between pads at any drill. The microvia pair
  is what makes the escape possible; the through pair matters for everything
  else.