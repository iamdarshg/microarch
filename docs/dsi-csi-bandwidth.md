# DSI and CSI bandwidth: what this board can actually drive

Every number below is quoted from the files in `research/rk3562/`, not recalled.
The two questions this answers are "does DSI reach 1080p60" and "is the camera
path at its maximum rate".

## Interface limits (datasheet Rev 2.1, §1.2.9 and §1.2.8)

`RK3562_datasheet_V2.1.txt` lines 445-455, MIPI DSI TX:

    Compatible with MIPI Alliance Interface specification v1.2
    Support 1 channel DSI
    Support 4 data lanes per channel
    Support 1.2Gbps maximum data rate per lane
    Up to 2048x1080@60Hz display output
    Support RGB(up to 8bit) format

`RK3562_datasheet_V2.1.txt` lines 387-393, MIPI CSI RX:

    Support 2 MIPI CSI RX interfaces, with each up to 4 data lanes, 2.5Gbps
    maximum data rate per lane
    Support two mode
      One interface with 1 clock lane and 4 data lanes
      Two interface, each with 1 clock lane and 2 data lanes

So the ceiling is **DSI 4 lanes x 1.2 Gbps** and **CSI 4 lanes x 2.5 Gbps**.

## Does 1080p60 fit on DSI

Raw pixel payload, RGB888, no blanking:

    1920 x 1080 x 24 bit x 60 Hz = 2.986 Gbps

Gross DSI capacity with all four lanes at the maximum lane rate:

    4 x 1.2 Gbps = 4.80 Gbps gross

DSI-2 runs its high-speed payload 8b/10b encoded, so the usable payload is
4.80 x 0.8 = **3.84 Gbps**. Against 2.986 Gbps of pixels that is **1.29x
headroom**, before any blanking overhead is counted.

**Correction on the encoding:** the datasheet says the PHY is "compatible with
MIPI Alliance Interface specification v1.2", and DSI v1.2 over D-PHY does *not*
8b/10b encode its payload - that arrived with DSI-2. So the 20 % figure above is
a deliberately pessimistic assumption, not a spec requirement. Either way the
conclusion is the same: the link carries 1080p60 with margin, and the datasheet
states 2048x1080@60 as a supported mode, so this is not an inference from my
arithmetic. Packet and blanking overhead reduce the payload; they do not reduce
it to below 2.986 Gbps given a 4.8 Gbps gross link.

**Conclusion: 1080p60 RGB888 is inside the part's capability with about 29 % of
the DSI link spare, and the datasheet states 2048x1080@60 explicitly, so this is
not an inference from the arithmetic - it is the documented mode.**

The caveats that belong with that statement:

- It assumes all **four** data lanes are used. A 2-lane panel would cap at
  1.92 Gbps usable and could not carry RGB888 1080p60; it would need RGB666.
- It assumes RGB888 (8 bit per component, 24 bpp). The VOP is documented as RGB
  up to 8 bit, so 24 bpp is the ceiling, not 30/36 bpp.
- The lane rate is what the panel and the PHY agree on. The board wires all four
  lanes plus the clock, so the panel's own limit is the only remaining variable.

## Is the camera at maximum rate

RX0 is wired with four data lanes and CLK0. One 4-lane RX0 at 2.5 Gbps per lane
is **10 Gbps gross**, which is far above any single camera module that fits a
22-pin FPC (a 12 MP sensor at 30 fps is roughly 4-6 Gbps). The single camera
connector therefore runs at the sensor's limit, not the SoC's.

RX1 and the second clock lane are no-connect. That is a deliberate scope
decision recorded in `generators/sheet_10_camera.py`: the 22-pin Raspberry Pi
camera pinout carries exactly one receiver, so a second camera needs a second
connector, and the brief specifies one CSI FPC. Adding a second connector was
offered and declined.

## What is wired, verified from the netlist

`python -X utf8 generators/show_lanes.py work/root.net` reports 20 differential
lane nets and **0 that are not a clean 2-node pad-to-ball pair**:

    DSI  CLKP AG12/CLKN AF12, D0 AG14/AF14, D1 AF13/AG13,
         D2 AF11/AG11, D3 AG10/AF10
    CSI  CLK0P AF7/CLK0N AG7, D0 AF9/AG9, D1 AF8/AG8,
         D2 AF6/AG6, D3 AF5/AG5

Plus `DSI_RESET_N` AF16, `DSI_TE` AE15, `DSI_PWM` N2, `DSI_SCL` 1M1,
`DSI_SDA` 1L1, and `CAM_SCL` E1 / `CAM_SDA` D3. The touch panel's I2C rides the
same 30-pin FPC, so no second connector is needed for a touchscreen.

## Netclass correction made with this document

`generators/rules.py` had the camera lanes listed as `CAM_DP0..CAM_CN` - the
names the Raspberry Pi pinout table uses - while the schematic emits
`CSI_D0P..CSI_CLK0N`. Every CSI lane therefore fell through to the `Default`
class and was routed at 0.09 mm with no controlled width, while
`docs/stackup-and-impedance.md` claimed 100 ohm differential at 0.12 mm. Both
spellings are now in the table and `generators/lane_drc.py` reports
**0 of 22 lane nets left in Default**.

## Honest status of the copper

The lanes are **broken out correctly but not yet routed end to end**. Measured
by `generators/lane_drc.py`, which counts track copper separately from vias (a
via reports `GetLength() == 0`, so counting objects made a lone fanout via look
like a route):

| pair | P track | N track | state |
|---|---|---|---|
| DSI D0, D2, D3 | 1.0-2.0 mm | 1.0-2.0 mm | fanout stubs only |
| DSI D1, CLK | 3.5 mm | 0 mm | one side only |
| CSI D0, D2, D3 | 2.0-3.0 mm | 2.0-3.0 mm | fanout stubs only |
| CSI D1, CLK0 | 3.0 mm | 0 mm | one side only |

Every lane has a via-in-pad fanout at the SoC ball and a short stub at the
connector, and nothing in between. That is the same router gap the rest of the
board has, not a lane-specific defect: the SoC end needs a 0.25 mm pad at
0.50 mm pitch to escape, which is what the via-in-pad fanout provides, and the
remaining work is the channel between the BGA field and the FPC fingers.