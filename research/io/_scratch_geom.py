import os, sys
ROOT = r'D:\CodeProjects\small-board'
sys.path.insert(0, os.path.join(ROOT, 'generators'))
import libs, kicad_sch as K

for un in (7, 10, 12):
    units = K.pin_units('small-board', 'RK3562')
    nm = K.pin_names('small-board', 'RK3562')
    pins = units[un]
    print('--- unit', un, 'pins', len(pins))
    for num, (x, y, ang) in sorted(pins.items(), key=lambda kv: (kv[1][1], kv[1][0])):
        print('  %-5s ang=%-3s x=%-8s y=%-8s %s' % (num, ang, x, y, nm.get(num, '')))