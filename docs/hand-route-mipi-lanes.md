# Hand-routing the 20 MIPI lane halves

Status at time of writing: **0 of 20 lanes are electrically complete.** Each lane is two
disjoint copper islands — a ~1 mm fanout stub at the SoC ball and a ~1 mm stub at the FPC
finger. `generators/lane_conn.py` proves this with zero-gap union-find over pads/tracks/vias;
`generators/route_coverage.py` disagrees because it only asks "does this pad touch any
copper", which both stubs satisfy.

Everything below was measured from the board with `pcbnew`, not drawn from a diagram.

## 1. Why the automatic routers cannot do this

1. **The lanes are order-inverted between the two ends — 10 of 10 pairs.**
   A monotone bundle (the standard `route_bundle.py` premise) can never satisfy a permutation,
   so it returned `0 of 10` on every run regardless of tuning.

   | lane | SoC ball | SoC x (mm) | finger | J901 x (mm) |
   |---|---|---|---|---|
   | D3 | AG10 / AF10 | 5.47 | 19 / 18 | 13.20 |
   | D2 | AF11 / AG11 | 5.97 | 17 / 16 | 12.20 |
   | CK | AG12 / AF12 | 6.47 | 21 / 20 | 14.20 |
   | D1 | AF13 / AG13 | 6.97 | 9 / 8 | 8.20 |
   | D0 | AG14 / AF14 | 7.47 | 7 / 6 | 7.20 |

   SoC left-to-right: `D3, D2, CK, D1, D0`. J901 left-to-right: `D0, D1, D2, D3, CK`.
   CSI has the same defect on J1001: SoC `D3(2.97) … D0(4.97), CLK0(3.97)` versus
   fingers `D0(25.6/26.1), D1(27.1/27.6), CLK0(28.6/29.1), D2(30.1/30.6), D3(31.6/32.1)`.

   **This ordering is not merely inconvenient, it is non-planar.** Going from one order to the
   other is the permutation (4,3,5,2,1) on the five lane pairs — it rises then falls, i.e. it is
   not monotone. A crossing-free fan between two ordered point sets exists only for a monotone
   ordering, so **no single-layer route for these ten nets exists, whatever the corridor width**.
   That is the real reason the corridor measurement (95–123 free 0.25 mm columns in every 1 mm
   row band) never helped, and the reason the 20-of-20 dry run wrote 118 shorts: the router was
   drawing the crossings the permutation forces.

   I briefly "corrected" this claim in favour of a planar channel construction and then checked
   the construction arithmetically: assigning corridors in finger-x order still leaves 52
   crossings between a lower lane's horizontal run and a higher lane's vertical drop. The
   original statement stands.

2. **The ball field cannot be escaped sideways.** `U1` is 0.500 mm pitch with 0.250 mm pads,
   leaving a 0.250 mm gap. A 0.12 mm track needs `0.12 + 2 × 0.089 = 0.298 mm`. There is
   **-0.048 mm of room** — a track cannot leave a DSI ball horizontally. The only escape is a
   via in the pad (0.20 mm barrel needs `0.189 mm`), which the board already uses 216 times.

3. **The finger field cannot be entered from an inner layer.** `J901` and `J1001` are both
   0.500 mm pitch with 0.300 mm pads → a 0.200 mm copper gap. A 0.12 mm track needs 0.32 mm
   and a 0.20 mm via needs 0.40 mm. **Both fail.** Every lane must travel on F.Cu for the first
   ~1.5 mm out of the finger, and the layer change has to happen beyond the finger field.

4. **`In1.Cu` is not a clean plane.** It carries **409 signal-track segments on 34 nets**
   because earlier router passes used it as general signal copper:
   `DDR_RZQ 63, PDM_CLK 58, I2C1_SCL 51, HALOW_JTAG_TDI 39, HALOW_JTAG_TRST_N 31,
   HALOW_JTAG_TCK 27, LED_STAT_A 20, GND 18, VCC_DDR 15, VSYS 9`.
   The recurring blocker on almost every 1 mm row is **`LED_STAT_A`**.
   Move or delete those nets and the corridor opens; leave them and no router will
   get through with 20 lanes at 0.32 mm pitch.

## 2. The free space that does exist

Measured on F.Cu (`other_rect` from `generators/route_share`):

```
J901 finger band  y 1.85 .. 6.60   pads present: 2  (both GND mount lugs at
                                    x 1.50..3.50 and x 19.40..21.40)
   => x 3.50 .. 19.40 is completely free for ~4.7 mm of height.
J1001 finger band y 6.90 .. 12.00  (same idea; CSI fingers start at x 25.10)
```
87 F.Cu tracks cross the DSI finger band on 53 nets, but they are all in the x > 21 region
(the CSI / camera side), so they do not contest x 3.5..19.4.

`In1.Cu` free fraction is 20.7–33.5 mm of free width per row for y = 3..22, with longest
contiguous runs of 4.6–16.3 mm (`generators/barrier_scan.py`). The corridor is wide enough
for 84–131 lanes; **escape shape, not width, is the problem.**

## 3. The hand-route recipe (derived, not yet executed)

Fan area: the free F.Cu band `x 3.50..19.40, y 1.85..6.60`.

**Ordering rule that avoids every crossing in the fan.** Put all ten microvia columns to the
RIGHT of all fingers (`x 16.0 … 19.2`), and stack the horizontal runs so that **Y decreases as
finger x increases**:

```
finger x (mm)   6.70  7.20  7.70  8.20  11.70  12.20  12.70  13.20  13.70  14.20
run Y  (mm)     5.28  4.96  4.64  4.32   4.00   3.68   3.36   3.04   2.72   2.40
```

Proof it is crossing-free: let `fx1 < fx2` be two fingers with `Y1 > Y2`. The riser at `fx2`
stops at `Y2` and its horizontal runs from `fx2` rightwards, so the riser at `fx1`
(which continues up to `Y1 > Y2`) is to the LEFT of `fx2` and cannot touch it. The horizontal
at `Y1` is above `Y2` and starts at `fx1`, so it never crosses the riser at `fx2`.
With the opposite ordering (`Y` increasing with `fx`) every right-hand riser punches through
the longer horizontals — that is the classic fan mistake.

Per lane:
1. F.Cu vertical from the finger pad centre `(fx, 1.018)` to `(fx, Y)`.
2. F.Cu horizontal from `(fx, Y)` to `(X, Y)`, `X ∈ {16.00 … 19.20}` at 0.32 mm pitch.
3. Microvia 0.20/0.10 in pad `F.Cu → In1.Cu` at `(X, Y)`.
4. In1 path from `(X, Y)` to the SoC fanout via (already present on 7 of 20 balls, e.g.
   `DSI_D0P` via at the ball) — this is the segment that needs the In1 clearance work.
5. Pair spacing along the corridor: `0.12 + 2 × 0.089 = 0.298 mm` minimum; use 0.32 mm so a
   pair is 0.32 mm centre-to-centre at the tightest and the intra-pair gap stays ≥ 0.09 mm.

**Do the same for CSI** on `J1001` (fingers x 25.10..35.60 at y = 6.122) with its own free band
`y 6.90..12.00`, remembering that the CSI order is also inverted.

## 4. What must be true before the lanes are worth routing

- The lanes are **worthless as isolated copper.** `route_short.py --join/--micro` can already
  draw a lane half; the project measured that adding 5 such halves produced a DRC-clean board
  that `lane_conn.py` still scored **0/20**, because the copper stopped at a via and never
  reached the other island. Do not add half-lanes: either close both islands or add nothing.
- The prior attempt that *did* close 20/20 in a dry run wrote **118 shorts and 159 crossings**
  because the router registered each lane's copper only after the whole batch. If you script
  this, register each lane's segments into the obstacle set **immediately** after committing it.

## 5. What the reports say

- `reports/routing-status.md` — full run-by-run log of every router attempt and every defect.
- `reports/final-report.md` — headline: **design-complete hand-off, not fab-ready.**
- `reports/validation-against-vendor-refs.md` §2.9/§2.10 — PCIe ribbon and IMU/compass.