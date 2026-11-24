"""Tweak _patch_spine.py: power symbols use Sch.pwr(), and pwr() records a point."""
import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))
p = os.path.join(HERE, "_patch_spine.py")
s = io.open(p, encoding="utf-8").read()

s = s.replace("""                if gnd_at_end:
                    self.S.comp(gnd_at_end, self.S.next_pwr_ref(), "GND",
                                ex, end, rot=0)""",
              """                if gnd_at_end:
                    self.S.pwr(gnd_at_end, ex, end, rot=0)""")
s = s.replace("""                if gnd_at_end:
                    self.S.comp(gnd_at_end, self.S.next_pwr_ref(), "GND",
                                end, ey, rot=0)""",
              """                if gnd_at_end:
                    self.S.pwr(gnd_at_end, end, ey, rot=0)""")

OLD_PWR = '''        name = net.split(":", 1)[1] if net.startswith("power:") else net
        self.comp("power:" + name, f"#PWR{self._next_pwr():03d}", name, x, y,
                  rot, mirror, hide_value=False)'''
NEW_PWR = '''        name = net.split(":", 1)[1] if net.startswith("power:") else net
        self.record(x, y, x, y, name)
        self.comp("power:" + name, f"#PWR{self._next_pwr():03d}", name, x, y,
                  rot, mirror, hide_value=False)'''

block = '''
OLD_PWR = %r
NEW_PWR = %r
assert src.count(OLD_PWR) == 1, "pwr anchor not unique"
src = src.replace(OLD_PWR, NEW_PWR)
''' % (OLD_PWR, NEW_PWR)

anchor = 'OLD_LBL = """    def label(self, name, x, y, rot=0, size=FONT, justify="left bottom"):'
assert anchor in s, "label anchor missing"
s = s.replace(anchor, block.strip() + "\n\n" + anchor)

io.open(p, "w", encoding="utf-8").write(s)
print("patch script updated")
