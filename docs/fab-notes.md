# Fabrication and assembly notes

Intended fabrication specification: **42.0 × 42.0 mm**, 1.60 mm, 8 layers,
1 oz outer copper, ENIG, 1.0 mm corner radius, double-sided assembly.
These notes are not a verified copy of a current manufacturing package.

> **Release status (2026-12-24): FAIL.** At audited source commit
> `b1956bde6f043a8634b16fcdc1635afbbd8cd95c`, the PCB has eight copper
> layers and a nominal 1.60 mm thickness but no serialized stackup. The
> older committed Gerber job (2026-12-01) reports finish `None` and
> uniform 0.1857 mm dielectrics rather than the intended ENIG/stackup.
> The nominal outline centerline is 42 × 42 mm; the 0.10 mm Edge.Cuts
> stroke is consistent with the job's 42.1 × 42.1 mm bounding dimensions.
> Neither the committed plots nor these notes establish PCBWay approval.
> See [the exact-source HDI release gate](pcbway-release-gate-ledger.md).

## Coordinate convention in `fab/centroid.csv`

`PosX/PosY` come from `kicad-cli pcb export pos`, which writes **Y-up**: a part
at board coordinate `y = 13.97 mm` appears as `-13.970000`, so the file spans
`x 1.46..40.53`, `y −41.00..−2.36`. That is KiCad's convention and is what
PCBWay/JLCPCB expect from a KiCad export, but it is not the Gerber convention
(Gerbers are Y-down from a bottom-left origin, per the `%MO`/`%TF` headers). A
placement engineer who reads the CPL against the Gerber origin without flipping
Y mirrors every part about the board's centre line. It is one sign, but it has
to be applied deliberately — recorded here so nobody has to rediscover it.

## What the fab must be told

| Item | Value | Why |
|---|---|---|
| Layers | 8 | see `docs/stackup-and-impedance.md` |
| Finished thickness | 1.60 mm ± 10 % | symmetric stack, no bow |
| Min track / gap | 0.10 mm / 0.08 mm | inside the 0.5 mm-pitch BGA field only |
| Min mechanical drill | 0.20 mm | laser vias are 0.10 mm, see below |
| Via types | microvia F–In1 and In6–B, through all | **this is an HDI order, not a standard 8-layer** |
| HDI class | 1+N+1 with laser-drilled outer vias | required by 0.5/0.65 mm mixed pitch |
| Via fill | resin fill + cap on microvias | otherwise paste wicks into the BGA field |
| Surface finish | ENIG | 0.5 mm pitch + FPC connectors |
| Solder mask | both sides, 0.05 mm min web | vendor QFN thermal pads are dense |
| Silkscreen | both sides, 0.8 mm min text | designators on ICs/connectors only |
| Controlled impedance | yes, see impedance table | 50 Ω SE / 90–100 Ω diff |
| Impedance coupon | include on the panel | there is no measurement without one |
| Board outline | Gerber + drill, rounded 1.0 mm | handling |
| Copper to edge | 0.50 mm | board setup rule |

**The HDI line is the one that changes the price.** A standard 8-layer service
cannot drill a 0.10 mm microvia, and a 0.5 mm-pitch 478-ball BGA cannot escape
on a standard 8-layer stack without them. Ask for HDI explicitly and ask for the
laser-via capability in writing; a "8 layer" quote that does not mention
microvias is a quote for a different board.

## Assembly

- **Both sides populated.** Front 1 097 pads, back 637 pads (`check_board.py`).
- **294 placement positions**, 85 BOM lines, 81 distinct values.
- Largest parts: U701 HaLow module 18.5 × 14.0 mm, U1 RK3562 13.9 × 13.9 mm,
  U601 AP6256 12 × 12 mm, U201/U202 FBGA-96 8 × 14 mm.
- **4 DNP positions**, all antenna matching: `C612`, `L601` (Wi-Fi π network),
  `C708`, `L701` (HaLow π network). They are matching elements fitted only if
  the antenna measures off 50 Ω; leaving them unpopulated is the default and is
  what the BOM prices.
- **Moisture sensitivity:** U1 MSL3, U501 eMMC MSL3, U601 MSL3. Bake per J-STD-033
  before reflow; the RK3562 datasheet states MSL3 with SnAgCu.
- **Reflow:** SnAgCu, peak 245 °C. The 1S Li-ion pack and the FPC antennas are
  NOT on the board at assembly time — they are hand-fitted.
- **No-connect policy:** 265 `no_connect` markers exist in the schematic
  (`triage_unwired.py`). They are deliberate: unused balls on the SoC, the
  eMMC's RFU balls, the AP6256's "floating, do not ground" pins. Do not
  "tidy" them by grounding.

## Hand-fit after assembly

| Part | How | Note |
|---|---|---|
| Li-ion cell | JST-PH at `J402` | pack with flying NTC lead → `R420` pad |
| Wi-Fi antenna | U.FL `J601` | dual-band 2.4/5 GHz required for 5 GHz |
| HaLow antenna | U.FL `J701` | 868/915 MHz, 50 Ω |
| Display | 30-pin 0.5 mm FPC `J901` | bottom-contact — check the panel's contact side |
| Camera | 22-pin 0.5 mm FPC `J1001` | standard Raspberry-Pi pinout |
| Speaker | JST-PH at `J1101` | BTL output: **neither lead may be grounded** |

## Connector contact-side warning, recorded because it is a mechanical failure

`J901` and `J1001` are JUSHUO `AFC01-S*-FCA-00`, which are **bottom-contact**
FPC connectors. A Raspberry-Pi camera module's ribbon is designed for a
**top-contact** Amphenol `F32Q`. Mating them with a straight FPC either does not
make contact or contacts the wrong side — electrically silent and mechanically
final. Two acceptable resolutions before ordering panels: fit a top-contact
connector, or specify a flipped FPC. This is stated on schematic sheet 09 as
well.

## Drill summary

The Excellon plots in `fab/` are historical exports, not a verified authority for
this source revision. The examples below describe intended classes; the exact
source via inventory and drill-output inconsistencies are recorded in the
[HDI release gate](pcbway-release-gate-ledger.md).

| Drill | Count | Class |
|---|---|---|
| 0.10 mm | see plot | laser microvia (HDI) |
| 0.20 mm | see plot | through via |
| 0.30 mm | see plot | through via / PTH |
| 0.90–1.00 mm | see plot | connector mounting |

The historical `annular_width 7` and `drill_out_of_range 4` counts below
have not been reproduced for the audited source and are not current release
waivers. The historical notes attributed them to **vendor
supplied** land patterns whose thermal vias are 0.20 mm and whose annular ring is
zero on a 0.20 mm hole (they are tented via-in-pad on the thermal pad, not
plated annuli). They are not routing errors and they do not affect a fab that
accepts 0.20 mm mechanical drills. If the chosen fab's minimum mechanical drill
is 0.30 mm, those thermal vias must be reduced in number or the pads re-drilled —
ask before ordering, do not assume.

## What is not claimed

No assembly drawing has been generated separately from the gerber fab layers;
the pick-and-place file plus the silkscreen are the assembly reference. No
panelisation was designed — the fab panels it. No conformal coat, no
underfill, no staking specified.