import os, sys
ROOT = r'D:\CodeProjects\small-board'
sys.path.insert(0, os.path.join(ROOT, 'generators'))
import libs, kicad_sch as K

for lib, name in (('tusb320', 'TUSB320LAIRWBR'), ('tps2561', 'TPS2561DRCR'),
                  ('esd4e05', 'TPD4E05U06DQAR_C138714'),
                  ('afc01_s40', 'AFC01-S40FCA-00')):
    units = K.pin_units(lib, name)
    nm = K.pin_names(lib, name)
    props = K.lib_props(lib, name)
    print('===', lib, '/', name, 'units', sorted(units))
    fp = props.get('Footprint')
    print('   Footprint prop:', fp)
    for un in sorted(units):
        rows = sorted(units[un].items(), key=lambda kv: (-kv[1][1], kv[1][0]))
        print('   unit', un, 'n=', len(rows))
        for num, (x, y, ang) in rows:
            print('     %-4s x=%-8s y=%-8s ang=%-4s %s' % (num, x, y, ang, nm.get(num, '')))