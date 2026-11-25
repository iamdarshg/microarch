"""One-shot: VDD_FEM must reach the module through R701, not the raw 3.3 V."""
import io

P = "generators/sheet_07_halow.py"
s = io.open(P, encoding="utf-8").read()

OLD = '"32": "HALOW_VBAT",       # VDD_FEM, 3.3 V -> see R701'
NEW = '"32": "HALOW_FEM_SEL",    # VDD_FEM via R701 from the 3.3 V rail'
assert s.count(OLD) == 1, s.count(OLD)
s = s.replace(OLD, NEW)

OLD2 = '''        net = "HALOW_VBAT"
        if ref in ("C703", "C704"):
            net = "VCC_3V3"          # VDD_IO'''
NEW2 = '''        net = "HALOW_VBAT"
        if ref in ("C703", "C704"):
            net = "VCC_3V3"          # VDD_IO
        if ref in ("C705", "C706"):
            net = "HALOW_FEM_SEL"    # VDD_FEM reservoir'''
assert s.count(OLD2) == 1, s.count(OLD2)
s = s.replace(OLD2, NEW2)

OLD3 = 'vpass(S, "R", "R701", "0R", "HALOW_VBAT", "HALOW_FEM_SEL", 540.0, 84.0,'
NEW3 = 'vpass(S, "R", "R701", "0R", "VCC_3V3", "HALOW_FEM_SEL", 540.0, 84.0,'
assert s.count(OLD3) == 1, s.count(OLD3)
s = s.replace(OLD3, NEW3)

io.open(P, "w", encoding="utf-8").write(s)
print("patched: VDD_FEM = R701 from VCC_3V3")