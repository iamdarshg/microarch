"""One-shot: AP6256 control goes on the 1.8 V GPIO1 bank, not the 3.3 V GPIO0 one.

WHY THIS REVERSES THE PREVIOUS PATCH. GPIO0 is the PMUIO0 domain, which the
datasheet pins at **3.3 V only**. AP6256 VDDIO here is 1.8 V. A 3.3 V push into a
1.8 V-referenced input is above VDDIO+0.3 V (electrical overstress), and going
the other way a 1.8 V output cannot meet a 3.3 V GPIO's VIH -- the datasheet
gives GPIO0 VIH as 0.7*VDD, i.e. 2.31 V, while AP6256 VO H min is VDDIO-0.4 =
1.4 V. So both directions were wrong and would have needed three level-shifter
chips.

THE FIX. Route all five control signals through the **GPIO1 bank**, which is
1.8 V here, so no translation is needed in either direction. GPIO1 is normally
fully consumed by eMMC (A0-A7, B0-B2) and SDMMC1 (C1-D0) + UART1 (D1-D4), but:

  * microSD/SDMMC0 is NOT fitted on this board (sheet 05 already no-connects it)
  * so its five signal balls are free: R25=GPIO1_B3, R26=GPIO1_B4,
    N25=GPIO1_B5, N26=GPIO1_B6, P25=GPIO1_B7
  * all five sit in VCCIO3/VCCIO4, both of which are tied to VCC_1V8 here

Note the vendor DTS disagrees about GPIO choice (`gpio0 RK_PB3/PB4` for WLAN,
`gpio0 RK_PC5/PC6/PC7` for BT) but those are 3.3 V balls used with a 3.3 V
module VDDIO on their board; our SDIO has to be 1.8 V for SDR104, so VDDIO is
1.8 V and the control pins must match it.

COST OF THIS: the microSD expansion is gone for good (its balls are now
control signals). The brief called microSD optional, and sheet 05 already says
so explicitly, so this is recorded rather than silently traded away.
"""
import io

P = "generators/sheet_01_soc.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''        # Wi-Fi / BT control. GPIO0 is the PMUIO0 domain = 3.3 V only, while
        # AP6256 VDDIO is 1.8 V here, so sheet 06 divides these down rather than
        # driving the module's inputs directly.
        "AE17": "WIFI_REG_ON", "AF18": "WIFI_WAKE_HOST",
        "AF16": "BT_REG_ON", "AE15": "BT_WAKE", "AG17": "BT_HOST_WAKE",
    }'''
NEW = '''    }'''
assert s.count(OLD) == 1, s.count(OLD)
s = s.replace(OLD, NEW)

OLD2 = '''    SYS_NC = (
        "1M1", "1L1", "E1", "D3",'''
NEW2 = '''    SYS_NC = (
        "AE17", "AF18", "AF16", "AE15", "AG17", "1M1", "1L1", "E1", "D3",'''
assert s.count(OLD2) == 1, s.count(OLD2)
s = s.replace(OLD2, NEW2)

OLD3 = '''    for p in ("AG23", "AE23", "Y26", "Y25", "Y27", "AA25", "AF21", "AF25",
              "1P12", "D26", "F26", "AE17", "AF18", "AF16", "AE15", "AG17"):'''
NEW3 = '''    for p in ("AG23", "AE23", "Y26", "Y25", "Y27", "AA25", "AF21", "AF25",
              "1P12", "D26", "F26"):'''
assert s.count(OLD3) == 1, s.count(OLD3)
s = s.replace(OLD3, NEW3)

io.open(P, "w", encoding="utf-8").write(s)

# ---- sheet 05: SDMMC0 balls become the AP6256 control signals ----------------
P5 = "generators/sheet_05_emmc.py"
t = io.open(P5, encoding="utf-8").read()

OLD4 = '''# SDMMC0 balls on the SoC: not fitted on this board (see docstring).
SDMMC0 = ["P27", "P25", "R25", "R26", "N25", "N26", "1R15", "AE22"]'''
NEW4 = '''# SDMMC0 is not fitted, so its signal balls are reassigned. Five of them are the
# AP6256 control signals: they sit in the 1.8 V VCCIO3/VCCIO4 domains, which is
# exactly AP6256's VDDIO here, so no level translation is needed in either
# direction. Using GPIO0 instead would have needed three translators -- GPIO0 is
# 3.3 V-only (PMUIO0) and AP6256 at 1.8 V tolerates at most VDDIO+0.3 V, while
# its 1.8 V outputs cannot reach a 3.3 V input's VIH.
SDMMC0_CTRL = {
    "R25": "WIFI_REG_ON",      # GPIO1_B3, out
    "R26": "BT_REG_ON",        # GPIO1_B4, out
    "N25": "WIFI_WAKE_HOST",   # GPIO1_B5, in
    "N26": "BT_WAKE",          # GPIO1_B6, out
    "P25": "BT_HOST_WAKE",     # GPIO1_B7, in
}
# Remaining SDMMC0 balls: genuinely unused.
SDMMC0 = ["P27", "1R15", "AE22"]'''
assert t.count(OLD4) == 1, t.count(OLD4)
t = t.replace(OLD4, NEW4)

OLD5 = '''                               | {"SDIO_DETN", "SDIO_PWREN"})'''
NEW5 = '''                               | {"SDIO_DETN", "SDIO_PWREN"}
                               | set(SDMMC0_CTRL.values()))'''
assert t.count(OLD5) == 1, t.count(OLD5)
t = t.replace(OLD5, NEW5)

OLD6 = '''        if num in SDMMC0:
            ncs.append(num)'''
NEW6 = '''        if num in SDMMC0_CTRL:
            wire[num] = SDMMC0_CTRL[num]
        elif num in SDMMC0:
            ncs.append(num)'''
assert t.count(OLD6) == 1, t.count(OLD6)
t = t.replace(OLD6, NEW6)

OLD7 = '''    S.text("SDMMC0 is unused: microSD was optional in the brief and the RAM",'''
NEW7 = '''    S.text("SDMMC0 is unused as a bus: microSD was optional in the brief. Its",'''
assert t.count(OLD7) == 1, t.count(OLD7)
t = t.replace(OLD7, NEW7)

io.open(P5, "w", encoding="utf-8").write(t)
print("patched: AP6256 control on GPIO1 (1.8 V); SDMMC0 balls reassigned")