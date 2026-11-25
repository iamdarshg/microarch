"""One-shot: register the five AP6256 control nets as cross-sheet signals.

They are single-node ON SHEET 01 by design -- the other end is on sheet 06 --
so `find_orphans.py` reported them as local orphans. Listing them in XSIG is the
intended way to say "this one leaves the sheet"; and if a name later disappears
from the sheet, the list is the reminder to look.
"""
import io

P = "generators/find_orphans.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''    "SDIO_CLK", "SDIO_CMD", "SDIO_DETN", "SDIO_PWREN",
    "SDIO_D0", "SDIO_D1", "SDIO_D2", "SDIO_D3",
}'''
NEW = '''    "SDIO_CLK", "SDIO_CMD", "SDIO_DETN", "SDIO_PWREN",
    "SDIO_D0", "SDIO_D1", "SDIO_D2", "SDIO_D3",
    # AP6256 enable / wake. Driven by PMUIO0 GPIO0 at 3.3 V (sheet 01) and
    # divided down to the module's 1.8 V VDDIO on sheet 06.
    "WIFI_REG_ON", "WIFI_WAKE_HOST", "BT_REG_ON", "BT_WAKE", "BT_HOST_WAKE",
}'''
assert s.count(OLD) == 1, s.count(OLD)
s = s.replace(OLD, NEW)
io.open(P, "w", encoding="utf-8").write(s)
print("patched: XSIG += five AP6256 control nets")