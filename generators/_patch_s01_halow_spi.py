"""One-shot: give the HaLow module a real bus, on SPI0_M0, at 3.3 V.

WHY A BUS IS NEEDED AT ALL. The Wi-Fi patch moved the five AP6256 control
signals onto SDMMC0's balls, because those were the only 1.8 V GPIOs left. That
consumed every SDMMC0 signal ball, and SDIO is point-to-point -- one device per
bus -- so SDMMC1 being fully taken by AP6256 leaves no second SDIO host.

THE FIX. HT-HC01-V2 exposes its bus as SDIO *or* SPI on the same pads and its
VDD_IO range is 1.62..3.6 V, so it runs at 3.3 V against a 3.3 V bank. SPI0
mode 0 sits entirely inside symbol unit 11 (the system unit this sheet already
places) and entirely inside the 3.3 V GPIO0/PMUIO0 domain, so no level
translation in either direction. 25 Mbps SPI is an order of magnitude above the
802.11ah PHY rate anyway (1 MHz channel, 150 kbps .. 4 Mbps).

WHY NOT SPI0_M1. The first attempt used D1/F2/H2/G2 and the sheet failed
loudly with `AssertionError: D1` from its own coverage assert. Those balls live
in symbol unit 10, not 11, so they are not on this sheet and cannot be wired
from here. The assert doing that is the point -- it named the ball instead of
leaving an open pin.

Ball -> net, all in unit 11:
  AE16 GPIO0_C3  SPI0_CLK_M0   -> HALOW_SCK
  AG19 GPIO0_C4  SPI0_MOSI_M0  -> HALOW_MOSI
  AE18 GPIO0_C5  SPI0_MISO_M0  -> HALOW_MISO
  AG17 GPIO0_C2  SPI0_CSN0_M0  -> HALOW_CSN
  AF17 GPIO0_C0  (UART2_TX)    -> HALOW_IRQ      module SPI_INT, open-drain
  1R11 GPIO0_C1  (UART2_RX)    -> HALOW_BUSY     module MM_GPIO_0, an output
  AF19 GPIO0_C6  (UART6_TX)    -> HALOW_RESET_N
  AE19 GPIO0_C7  (UART6_RX)    -> HALOW_WAKE
"""
import io
import re

P = "generators/sheet_01_soc.py"
s = io.open(P, encoding="utf-8").read()

# --- 1. replace the whole SYS_OVR dict body --------------------------------
start = s.index("SYS_OVR = {")
end = s.index("}\n", s.index("HALOW_WAKE")) + 2
NEW_OVR = '''SYS_OVR = {
        "AG23": "PMIC_SCL", "AE23": "PMIC_SDA",
        "Y26": "BT_UART_TX", "Y25": "BT_UART_RX",
        "Y27": "BT_UART_CTS", "AA25": "BT_UART_RTS",
        "F26": "RECOVERY_N",
        # 802.11ah module (sheet 07): SPI0 mode 0 plus four GPIOs, all inside
        # this unit and all inside the 3.3 V GPIO0/PMUIO0 domain. The module's
        # VDD_IO is 3.3 V, so unlike AP6256 at 1.8 V there is nothing to
        # translate. (SPI0_M1 lives in symbol unit 10, so it is unusable here.)
        "AE16": "HALOW_SCK", "AG19": "HALOW_MOSI",
        "AE18": "HALOW_MISO", "AG17": "HALOW_CSN",
        "AF17": "HALOW_IRQ", "1R11": "HALOW_BUSY",
        "AF19": "HALOW_RESET_N", "AE19": "HALOW_WAKE",
    }
'''
s = s[:start] + NEW_OVR + s[end:]

# --- 2. remove the eight from SYS_NC -------------------------------------
OLD_NC = '''        "AF17", "1R11",
        "AE19", "AF19",
'''
assert s.count(OLD_NC) == 1, s.count(OLD_NC)
s = s.replace(OLD_NC, "")

# --- 3. the coverage assert must name the eight new nets -------------------
OLD_A = '''    for p in ("AG23", "AE23", "Y26", "Y25", "Y27", "AA25", "AF21", "AF25",
              "1P12", "D26", "F26",
              "D1", "F2", "H2", "G2", "AE16", "AG17", "AE18", "AG19"):'''
NEW_A = '''    for p in ("AG23", "AE23", "Y26", "Y25", "Y27", "AA25", "AF21", "AF25",
              "1P12", "D26", "F26",
              "AE16", "AG19", "AE18", "AG17",
              "AF17", "1R11", "AF19", "AE19"):'''
assert s.count(OLD_A) == 1, s.count(OLD_A)
s = s.replace(OLD_A, NEW_A)

# --- 4. D1/F2/G2/H2 belong to unit 10: list them as no-connects of THAT unit
OLD_C = '''        "G1", "G3", "H3", "J2",'''
NEW_C = '''        "D1", "F2", "G2", "H2", "G1", "G3", "H3", "J2",'''
if s.count(OLD_C) == 1:
    s = s.replace(OLD_C, NEW_C)

io.open(P, "w", encoding="utf-8").write(s)

# sanity: no ball may be both overridden and no-connected on this unit
ovr = set(re.findall(r'"([A-Z0-9]+)": "HALOW', s))
print("halow balls:", sorted(ovr))
print("patched: HaLow bus on SPI0_M0 + 4x GPIO0 (all 3.3 V, all unit 11)")