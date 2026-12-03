# Charger release hold: what resets to what, and the three ways to close it

Status: **OPEN**. Fabrication is on hold because of this, and no cell may be
attached to the board until it is closed. Everything below is read from
`research/power/TI_BQ25895_datasheet.txt` (SLUSC88C) or measured on the board,
and each claim says which.

## The defect

The BQ25895 resets into a charging state that the pack cannot survive.

| fact | value | source |
|---|---|---|
| `REG03` bit 4 `CHG_CONFIG` reset value | **1 = charge enable** | datasheet register table, line 3441-3489 |
| `REG04` `ICHG[6:0]` reset value | **0100000 = 2048 mA** | same table; weights 4096/2048/1024/512/256/128/64 mA |
| `ICHG = 000000` | disables charge | same |
| pack fitted (nominal) | 800 mAh XDS102535 | brief |
| resulting C-rate at reset | **2.56 C** | 2048 / 800 |

2048 mA is the chip's reset value, not a decision made on this board, and it is
2.56 C on the cell the brief calls for. Nothing in software can prevent the
first few milliseconds at that current, because ICHG is register-only — there is
no pin that sets it.

The board currently **enables** that state in hardware as well: `CHG_CE` is tied
to GND through `R405` (10 kΩ), which is `generators/sheet_04_power.py:246-247`.
So charging starts the moment VBUS and a cell are both present.

## What limits the damage today, and what does not

- **`ILIM` does limit it, partially.** `R404` is 260 Ω; the datasheet (line 369,
  and the worked example at line 2771) gives `IINMAX = KILIM / RILIM` with
  `KILIM = 390` max, i.e. about 1.5 A of input current at 5 V. In NVDC the input
  feeds SYS with the remainder going to the cell, so the charge current cannot
  exceed roughly `(5 V × 1.5 A − P_sys) / V_bat` ≈ 1.7 A with a light load.
  **That is still ~2.1 C**, so ILIM reduces the excess but does not remove it.
- **The `TS` network does not protect against this.** It is a temperature
  interlock (correctly wired for a 10 kΩ B1=3435 NTC, including the mandatory
  thermistor — see `R420`), and it cannot see current.
- **`EN_TERM` / `ITERM` are irrelevant here**: this is a start-of-charge
  overcurrent, not a termination problem.

## The three ways to close it

### A. Fit nothing at `R405` (DNP) — one BOM flag, no layout change

The datasheet says of `CE` (line 403): *"The pin contains an internal pull-up to
maintain default high logic"*, and line 363: *"Battery charging is enabled when
CHG_CONFIG = 1 and CE pin = Low."*

So leaving `R405` unfitted makes `CE` high at power-up and **charging stays off**
regardless of the `CHG_CONFIG = 1` reset value.

- **Cost:** one line marked DNP. No track, no pad, no re-route, no placement
  change.
- **Gain:** the 2.56 C state can never occur, on any power-up, with any firmware.
- **Price:** with no GPIO on `CE`, software also cannot *turn charging on*. The
  product still runs from the cable — in NVDC `SYS` is supplied from `VBUS` — so
  a flat cell is not a boot deadlock, but the cell then never charges. That makes
  A a **safety state, not a shipping configuration**: it is the right thing to
  fit on the first power-up and bench-test board, and the wrong thing to ship.

### B. Drive `CE` from a SoC GPIO — the shipping fix, but it needs a board change

`generators/free_gpios.py` reports **32 of 108 GPIO balls unused** by the
assembled netlist. The best candidate is **`AF22` = `GPIO0_A3_u`**:

- it is free (`generators/ball_net.py` confirms it appears in no net);
- it sits in `GPIO0` = `PMUIO0` = **3.3 V**, the same domain as the charger's
  logic pins, so no shifter is needed;
- the `_u` suffix means its **reset state is pulled up**, which is exactly the
  safe direction: `CE` high at reset (charging off), and firmware drives it low
  only after it has written `ICHG` and `ITERM`.

Board cost: one track from `AF22` to the `CE` net. `AF22` is currently in
`SYS_NC` (`generators/sheet_01_soc.py:211`), i.e. it is drawn as a no-connect, so
the change is: remove it from `SYS_NC`, add `"AF22": "CHG_CE"` to `SYS_OVR`, and
in `generators/sheet_04_power.py` stop tying `CHG_CE` to GND (delete `R405`, keep
the trace to the pin). Then the netlist carries a real net to a real BGA ball and
the board must be rebuilt and re-routed.

**This is the correct shipping configuration.** It is not applied yet because the
routing of the frozen placement is in flight, and a schematic change that adds a
net to a 0.5 mm-pitch BGA ball invalidates that route.

### C. Ship as-is and rely on firmware

Rejected. It accepts a 2.56 C first-charge on every cold start, and the very
first one happens with a fully discharged cell, which is when a cell tolerates
overcurrent least.

## Recommendation

1. **Bench bring-up (no cell):** fit nothing at `R405`. Charging is then
   impossible by construction, which is what "no cell attached" should mean in
   hardware, not just in a note.
2. **Before any cell is attached:** apply **B**. The sequence firmware must
   follow is fixed by the datasheet's own ordering requirement — write `ICHG`
   and `ITERM` first, *then* drive `CE` low — because `CE` low is what starts the
   charge.
3. **Never** rely on C.

## Why this is written down instead of just fixed

The value of the hold is that it survives a hand-off. A reader who has only this
board and no context needs three things: that the state is dangerous, that the
cause is a datasheet reset value and not a wiring mistake, and that the fix is
one no-fit plus one GPIO rather than a redesign. Those are the three sections
above. The one thing this document cannot do is verify the fix on hardware — no
cell has been attached to this board, and none should be until B is applied.