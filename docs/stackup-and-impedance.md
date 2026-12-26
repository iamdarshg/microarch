# Stackup and impedance

Intended stackup: eight layers, 1.60 mm finished, symmetric about the mid-plane.
The table below records the design intent associated with `generators/pcb_api.py::DIELECTRICS`,
not an independently verified PCBWay manufacturing stackup.

> **Release status (2026-12-24): FAIL.** At audited source commit
> `b1956bde6f043a8634b16fcdc1635afbbd8cd95c`, the canonical PCB has no
> serialized stackup. The Dec 1 Gerber export in that historical commit differs
> from the intended table; the obsolete export is retired from current main.
> The intended stackup below is the working design reference, not a confirmed
> manufacturing stackup. Generate a new export only from the accepted revision.
> The documented HDI build-up, actual via spans, and selected stackup do
> not yet have a matching process approval. Do not interpret the generic
> JLC/PCBWay equivalence statement as a confirmed quote or approval. The
> intended specifications below are unchanged. See the
> [exact-source HDI release gate](pcbway-release-gate-ledger.md).

## Copper and dielectric

| Layer | Function | Cu (µm) | Dielectric to next (mm) | Material |
|---|---|---|---|---|
| F.Cu | components, fine-pitch escape, RF | 35 | 0.100 | prepreg 1080×1 |
| In1.Cu | signal (DRAM byte lanes 0/1, DSI) | 35 | 0.200 | core |
| In2.Cu | **GND plane, continuous** | 35 | 0.200 | core |
| In3.Cu | signal (DRAM byte lanes 2/3, CSI) | 35 | 0.320 | core (centre) |
| In4.Cu | signal (power distribution, DDR CA) | 35 | 0.200 | core |
| In5.Cu | **GND plane, continuous** | 35 | 0.200 | core |
| In6.Cu | signal (spare, DSI/CSI return ref) | 35 | 0.100 | prepreg 1080×1 |
| B.Cu | components, RF, bulk power | 35 | — | — |

Total 1.60 mm = 1.32 mm dielectric + 8 × 0.035 mm copper.

**Why two ground planes and no power planes.** Every rail on this board is made
by a switching converter whose loop is local to the part: BUCK1–5 sit inside the
RK809 footprint and return to the ground plane 0.5 mm away. A power *plane*
would therefore buy nothing and cost a reference layer. What the board cannot
tolerate is a reference discontinuity under the DDR bus or the MIPI pairs, so
In2 and In5 are solid ground from edge to edge with no splits, and every signal
layer has an adjacent ground at 0.10–0.20 mm.

## Impedance targets

Single-ended 50 Ω and differential 90 Ω are computed for **εr = 4.2** (the FR-4
class these fabs quote at 1 MHz) and 35 µm copper. The fab will adjust the trace
width if its own coupon material differs; these are the widths the board file
uses, so a substitution must be re-confirmed rather than silently applied.

| Net group | Reference | Type | Target | Width / gap | Where |
|---|---|---|---|---|---|
| Wi-Fi 2.4/5 GHz `ANT`, `WL_BT_ANT` | In1 (0.10 mm) | microstrip | 50 Ω SE | 0.30 mm | F.Cu |
| HaLow 868/915 MHz `HALOW_ANT*` | In6 ↔ In5 (0.10/0.20) | microstrip | 50 Ω SE | 0.30 mm | B.Cu |
| DSI clock + 4 lanes | In1 | stripline diff | 100 Ω diff | 0.12 / 0.15 mm | F.Cu |
| CSI clock + 4 lanes | In3 | stripline diff | 100 Ω diff | 0.12 / 0.15 mm | F.Cu |
| USB2 `USB_DP/DN`, `SOC_USB_*` | In1 | microstrip diff | 90 Ω diff | 0.15 / 0.13 mm | F.Cu |
| DDR3 DQ/DQS | In2/In5 | stripline SE | 50 Ω SE | 0.10 mm | In1/In3 |
| DDR3 CLK (differential) | In2/In5 | stripline diff | 100 Ω diff | 0.10 / 0.13 mm | In1/In3 |
| everything else | nearest plane | — | 50 Ω nominal | class default | — |

`generators/rules.py` carries the matching net classes (`RF50`, `RF900`, `MIPI`,
`DDR`, `Power`, `Fine`, `Default`) and is applied to the board **at build time**
(see `pcb_api.build`), so a rebuilt board cannot silently revert to 0.2 mm
default clearance.

## Drill and via classes

| Via | Drill | Pad | Span | Use |
|---|---|---|---|---|
| micro | 0.10 mm | 0.20 mm | F–In1, In6–B | BGA escape, the only thing that fits a 0.5 mm pitch |
| laser-stack | 0.10 mm | 0.20 mm | In1–In2 | DQ breakout out of the DRAM field |
| through | 0.20 mm | 0.30 mm | all | general |
| through | 0.30 mm | 0.45 mm | all | power |
| PTH | 0.30–1.00 mm | — | all | connectors |

0.5 mm pitch, 0.30 mm ball, 0.24 mm finished pad leaves a 0.26 mm gap: one
0.10 mm track with 0.08 mm to each neighbour. That is why the `Fine` class is
0.08 mm clearance and 0.10 mm track, and why the escape needs microvias rather
than through-drills.

## What is NOT claimed

- No impedance coupon measurement exists — these are computed widths, stated as
  such.
- No insertion-loss or eye-diagram simulation was run. The DDR and MIPI figures
  are geometry, not signal integrity.
- Rockchip publishes no length-matching or impedance rule for RK3562; the targets
  in `docs/routing-plan.md` are ours and are labelled ours.
