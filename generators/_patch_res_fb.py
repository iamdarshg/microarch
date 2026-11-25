"""One-shot: `Res` needs an "FB" kind for the AP6256 VBAT ferrite.

`Res(S, kind, ...)` maps kind -> symbol via a 3-entry dict, so a ferrite bead
cannot be placed with the idiom layer. Rather than hard-code a symbol call in
sheet 06 (which would bypass `snap`/`label`/`both`), add the kind. Device's
ferrite symbol is `FerriteBead_Small` (note: NOT `Ferrite_Bead_Small`, which
does not exist -- the KeyError is what surfaced this).
"""
import io

P = "generators/ic_sheet.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''        self.libid = {"R": "Device:R_Small", "C": "Device:C_Small",
                      "L": "Device:L_Small"}[kind]'''
NEW = '''        self.libid = {"R": "Device:R_Small", "C": "Device:C_Small",
                      "L": "Device:L_Small",
                      "FB": "Device:FerriteBead_Small"}[kind]'''
assert s.count(OLD) == 1, s.count(OLD)
s = s.replace(OLD, NEW)
io.open(P, "w", encoding="utf-8").write(s)
print("patched: Res kinds += FB (Device:FerriteBead_Small)")