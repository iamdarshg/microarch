"""One-shot: fix sheet 04's four real wiring defects.

1. TS3USB221 channel A/B swapped (see docstring in _patch_globalnets.py).
2. S driven by a net nothing generates -> now CHG_DSEL.
3. STAT/INT open-drain, no pull-up -> 2.2k / 10k to VCC_3V3.
4. BB_FB2 floating -> GND (no runtime voltage scaling on the adjustable part).

Plus: CHG_OTG and CHG_QON no-connected (neither function is used), BB EN tied
to VSYS (the 3V3 stage must come up whenever power is present), and DSEL gets
the 10k pull-up the BQ25895 datasheet explicitly requires.
"""
import io

P = "generators/sheet_04_power.py"
s = io.open(P, encoding="utf-8").read()

OLD_CHG = '''    chg.wire({
        "1": "VBUS_C", "2": "USB_DP", "3": "USB_DN",
        "4": "CHG_STAT", "5": "PMIC_SCL", "6": "PMIC_SDA",
        "7": "CHG_INT", "8": "CHG_OTG", "9": "CHG_CE",
        "10": "CHG_ILIM", "11": "CHG_TS", "12": "CHG_QON",
        "13": "VBAT", "14": "VBAT", "15": "VSYS", "16": "VSYS",
        "17": "GND", "18": "GND", "19": "SW_CHG", "20": "SW_CHG",
        "21": "CHG_BTST", "22": "CHG_REGN", "23": "CHG_PMID",
        "24": "CHG_DSEL", "25": "GND",
    })'''
NEW_CHG = '''    chg.global_nets.update({"CHG_STAT", "CHG_INT", "CHG_DSEL"})
    chg.wire({
        "1": "VBUS_C", "2": "USB_DP", "3": "USB_DN",
        "4": "CHG_STAT", "5": "PMIC_SCL", "6": "PMIC_SDA",
        "7": "CHG_INT", "8": "CHG_OTG", "9": "CHG_CE",
        "10": "CHG_ILIM", "11": "CHG_TS", "12": "CHG_QON",
        "13": "VBAT", "14": "VBAT", "15": "VSYS", "16": "VSYS",
        "17": "GND", "18": "GND", "19": "SW_CHG", "20": "SW_CHG",
        "21": "CHG_BTST", "22": "CHG_REGN", "23": "CHG_PMID",
        "24": "CHG_DSEL", "25": "GND",
    })
    # The OTG boost output is not used (the board has no 5 V output) and QON
    # duplicates the PWRON path, so both become explicit no-connects.
    chg.nc("8")
    chg.nc("12")
    # STAT/INT are open-drain outputs. Without a pull-up they can only ever
    # read low, so the charge-status interrupt would never be usable. 2.2k is
    # the datasheet value for the STAT LED; 10k suits INT.
    r = Res(S, "R", "R415", "2.2k", 214.0, 260.0)
    r.both("CHG_STAT", "VCC_3V3")
    r = Res(S, "R", "R416", "10k", 214.0, 274.0)
    r.both("CHG_INT", "VCC_3V3")
    # DSEL: "Connect the DSEL to a logic rail via 10-KOhm resistor. The pin is
    # normally float and pull-up by external resistor." Without it the mux
    # select floats and the USB path is undefined.
    r = Res(S, "R", "R417", "10k", 228.0, 274.0)
    r.both("CHG_DSEL", "VCC_3V3")'''
assert s.count(OLD_CHG) == 1, "charger wire block changed"
s = s.replace(OLD_CHG, NEW_CHG)

OLD_BB = '''    bb.wire({
        "1": "GND", "2": "SYS_PG", "3": "BB_VAUX", "4": "GND",
        "5": "BB_FB", "6": "BB_FB2", "7": "VCC3V3_SYS",
        "9": "BB_L2", "10": "GND", "11": "BB_L1",
        "12": "VSYS", "14": "SYS_EN", "15": "GND",
    })'''
NEW_BB = '''    bb.global_nets.update({"BB_VAUX"})
    bb.wire({
        "1": "GND", "2": "SYS_PG", "3": "BB_VAUX", "4": "GND",
        "5": "BB_FB",
        # FB2 is a voltage-scaling INPUT on the adjustable part: "A high level
        # on this pin enables a transistor which pulls pin FB2 to GND."
        # Floating is undefined, so it is grounded -- no runtime voltage change.
        "6": "GND", "7": "VCC3V3_SYS",
        "9": "BB_L2", "10": "GND", "11": "BB_L1",
        # EN tied to VSYS: the 3V3 stage must come up whenever power is
        # present, because the PMIC on sheet 03 is powered from its output.
        "12": "VSYS", "14": "VSYS", "15": "GND",
    })'''
assert s.count(OLD_BB) == 1, "buck-boost wire block changed"
s = s.replace(OLD_BB, NEW_BB)

OLD_PG = '''    S.text("Vout = 0.8V x (1 + 250k/80.6k) = 3.28 V ; 2 A rating covers the PMIC",
           250.0, 148.0, size=1.016, italic=True)'''
NEW_PG = '''    # PGOOD is open-drain, so it needs a pull-up; show it as a real signal
    # (a front-panel LED is the one thing a board this size can do with it).
    r = Res(S, "R", "R418", "10k", 366.0, 96.0)
    r.both("SYS_PG", "VCC3V3_SYS")
    S.text("Vout = 0.8V x (1 + 250k/80.6k) = 3.28 V ; 2 A rating covers the PMIC",
           250.0, 148.0, size=1.016, italic=True)'''
assert s.count(OLD_PG) == 1, "FB text anchor changed"
s = s.replace(OLD_PG, NEW_PG)

io.open(P, "w", encoding="utf-8").write(s)
print("patched sheet_04_power.py")
