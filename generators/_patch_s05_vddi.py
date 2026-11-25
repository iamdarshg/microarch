"""One-shot: route the eMMC's VDDI ball into the map instead of labelling it late."""
import io

P = "generators/sheet_05_emmc.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''                 **{b: "GND" for b in VSS}),'''
NEW = '''                 **{b: "EMMC_VDDI" for b in VDDI},
                 **{b: "GND" for b in VSS}),'''
assert s.count(OLD) == 1
s = s.replace(OLD, NEW)

OLD2 = '''    em.label(VDDI[0], "EMMC_VDDI")\n'''
assert s.count(OLD2) == 1
s = s.replace(OLD2, "")

io.open(P, "w", encoding="utf-8").write(s)
print("patched: VDDI routed through wire()")
