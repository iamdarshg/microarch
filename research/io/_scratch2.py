import sys, os, re
GEN = r"D:\CodeProjects\small-board\generators"
sys.path.insert(0, GEN)
import libs, kicad_sch as K

blk = K.resolve_extends("small-board", "RK3562")
for u in (12,):
    m = re.search(r'\(symbol "RK3562_%d_1"(.*?)\n\t\t\)\n' % u, blk, re.S)
    body = m.group(1)
    rows = re.findall(
        r'\(pin (\w+) \w+\s*\(at ([-\d.]+) ([-\d.]+) (\d+)\)'
        r'.*?\(name "([^"]*)".*?\(number "([^"]+)"', body, re.S)
    for pin_type, x, y, ang, name, num in rows:
        print(f"{num:5s} {name:22s} {pin_type:10s} at {x},{y} ang {ang}")
    print("count", len(rows))
print("=== symbol props of pz127 ===")
print(list(K.pin_units("pz127_1x04", "PZ127-1-04-Z").items()))
print("=== ts ===")
print(list(K.pin_units("TS-1187A", "TS-1187A-B-A-B").items()))