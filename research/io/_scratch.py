import sys, os
GEN = r"D:\CodeProjects\small-board\generators"
sys.path.insert(0, GEN)
import libs, kicad_sch as K

for u in (12, 10):
    d = K.pin_units("small-board", "RK3562")
    pins = d.get(u) or {}
    print("=== unit", u, "count", len(pins))
    for num in sorted(pins):
        print("  ", num, pins[num])