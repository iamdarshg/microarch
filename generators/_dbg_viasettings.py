"""List the via-related design-setting attributes on this pcbnew build.

Written because `m_MicroViasAllowed` does not exist on 9.0.7 and a guess-and-set
loop that silently does nothing is worse than no attempt: DRC kept judging 0.20
mm microvias against the 0.30 mm through-via minimum with no indication that the
setting had not been applied.
"""
import pcbnew

b = pcbnew.BOARD()
ds = b.GetDesignSettings()
names = [a for a in dir(ds) if not a.startswith("__")]
for key in ("icro", "ia", "Via", "Via", "rch", "onn"):
    hits = sorted(n for n in names if key in n)
    if hits:
        print("[%s] %s" % (key, ", ".join(hits)))
print()
print("all attributes mentioning 'via' or 'micro':")
print(", ".join(sorted(n for n in names
                       if "via" in n.lower() or "micro" in n.lower())))