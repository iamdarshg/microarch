"""One-shot: pins 8/12 were BOTH in the netmap and in nc=, so the netmap won.

`Part.wire()` labels every key in the netmap; listing the same pin in `nc=` only
prevents the "no net and no no-connect" assertion. The label was therefore still
drawn and `CHG_OTG`/`CHG_QON` survived as one-node nets. A pin is eolither
connected or no-connected -- remove them from the netmap.
"""
import io

P = "generators/sheet_04_power.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''        "7": "CHG_INT", "8": "CHG_OTG", "9": "CHG_CE",
        "10": "CHG_ILIM", "11": "CHG_TS", "12": "CHG_QON",'''
NEW = '''        "7": "CHG_INT", "9": "CHG_CE",
        "10": "CHG_ILIM", "11": "CHG_TS",'''
assert s.count(OLD) == 1, "charger pin map changed"
s = s.replace(OLD, NEW)
io.open(P, "w", encoding="utf-8").write(s)
print("patched: pins 8/12 are no-connects only")

# find_orphans.py must know that SOC_USB_* leaves the sheet.
Q = "generators/find_orphans.py"
t = io.open(Q, encoding="utf-8").read()
OLDX = '''    "PMIC_SNSP", "PMIC_SNSN",
}'''
NEWX = '''    "PMIC_SNSP", "PMIC_SNSN",
    # USB2 host pair: the mux common pins on sheet 04, consumed by the RK3562
    # USB2 host balls on sheet 01.
    "SOC_USB_DP", "SOC_USB_DN",
}'''
assert t.count(OLDX) == 1, "XSIG block changed"
io.open(Q, "w", encoding="utf-8").write(t.replace(OLDX, NEWX))
print("patched: SOC_USB_* registered as cross-sheet")
