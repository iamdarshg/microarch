"""One-shot: pass no-connect pins INSIDE wire(), not after it.

`Part.wire()` asserts that every pin is either given a net or listed in `nc`,
so calling `usb.nc("A8")` after `usb.wire(...)` can never work -- the assertion
fires first. That is the helper doing its job: a pin with neither a net nor an
explicit no-connect is an open circuit nobody decided about.
"""
import io

P = "generators/sheet_04_power.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''        "1": "GND", "2": "GND", "3": "GND", "4": "GND",
    })
    # SBU1/SBU2 carry no function in a USB2-only product. No-connect them
    # explicitly rather than leaving two stub labels that look unfinished.
    usb.nc("A8")
    usb.nc("B8")'''
NEW = '''        "1": "GND", "2": "GND", "3": "GND", "4": "GND",
    },
        # SBU1/SBU2 carry no function in a USB2-only product. No-connecting
        # them is a decision; leaving them bare looks like an oversight.
        nc=("A8", "B8"))'''
assert s.count(OLD) == 1, "usb.wire block changed"
s = s.replace(OLD, NEW)
io.open(P, "w", encoding="utf-8").write(s)
print("patched: nc inside wire()")
