"""One-shot: route the charger's D+/D- through the mux, not around it.

THE BUG: the charger's pins 2/3 were wired straight to `USB_DP`/`USB_DN`, the
same nets as the receptacle. That shorts the charger's BC1.2 detector
permanently onto the receptacle, so the mux channel 2 (`CHG_DP`/`CHG_DN`) had
nothing on it and both mux pins 3/4 became single-node nets. The whole point of
the TS3USB221 is that the charger sees D+/D- ONLY while DSEL says detection is
running; wiring it around the mux defeats that and additionally puts the
charger's clamp diodes on the USB2 lines all the time.

CORRECT: receptacle -> mux channel 1; charger -> mux channel 2; mux common (D+/D-)
-> SoC. `CHG_DP`/`CHG_DN` are what connect the charger to channel 2.

ALSO: `chg.nc("8")` / `chg.nc("12")` after `wire()` left the labels in place
(orphans) because `wire()` had already drawn them. No-connects must be passed
into `wire(nc=...)` so the pin gets the marker INSTEAD of a label.
"""
import io

P = "generators/sheet_04_power.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''        "1": "VBUS_C", "2": "USB_DP", "3": "USB_DN",
        "4": "CHG_STAT", "5": "PMIC_SCL", "6": "PMIC_SDA",
        "7": "CHG_INT", "8": "CHG_OTG", "9": "CHG_CE",'''
NEW = '''        "1": "VBUS_C", "2": "CHG_DP", "3": "CHG_DN",
        "4": "CHG_STAT", "5": "PMIC_SCL", "6": "PMIC_SDA",
        "7": "CHG_INT", "8": "CHG_OTG", "9": "CHG_CE",'''
assert s.count(OLD) == 1, "charger pin map changed"
s = s.replace(OLD, NEW)

OLD2 = '''        "24": "CHG_DSEL", "25": "GND",
    })
    # The OTG boost output is not used (the board has no 5 V output) and QON
    # duplicates the PWRON path, so both become explicit no-connects.
    chg.nc("8")
    chg.nc("12")'''
NEW2 = '''        "24": "CHG_DSEL", "25": "GND",
    },
        # OTG boost is unused (no 5 V output on this board) and QON duplicates
        # the PWRON path. Passed as nc= so the pins get a no-connect marker
        # instead of a label -- nc() after wire() leaves the label behind and
        # the net shows up as a one-node orphan.
        nc=("8", "12"))'''
assert s.count(OLD2) == 1, "charger nc block changed"
s = s.replace(OLD2, NEW2)

io.open(P, "w", encoding="utf-8").write(s)
print("patched: charger D+/D- through the mux")
