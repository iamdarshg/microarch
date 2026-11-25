"""One-shot: give every VCCIO domain a real source through a 0 R link.

THE DEFECT: RAILS listed VCCIO1..VCCIO6 as their own nets and decoupled them,
but nothing in the whole design drives them -- netlist showed
`VCCIO1 [('C114','1'), ('U1','1L3')]`, i.e. a capacitor and a SoC pin and no
source. Every IO bank on the part would be unpowered while the sheet looked
finished. find_orphans.py missed it because a two-node net is not an orphan.

THE VOLTAGE CHOICE (and exactly how much of it is verified):
  VCCIO3 = VCC_1V8    TRM p1261 names "VCCIO3GPIO1b5/VCCIO3GPIO1b6" for
                      sdmmc_cdata2/3, and the RK3562 pin list puts eMMC on
                      GPIO1_A*. So VCCIO3 powers the GPIO1 bank, which carries
                      eMMC (HS400 needs 1.8 V IO) and SDMMC1/Wi-Fi. 1.8 V on
                      this domain is what makes SDR104 legal for the AP6256 too.
  everything else      3.3 V, by peripheral voltage. There is NO published
                      GPIO-bank -> VCCIO table (TRM has only the poc_vccio*_vd
                      readback registers, datasheet groups all six together),
                      so each domain gets a 0 R from its chosen rail and can be
                      moved without a layout change. Confirm at bring-up by
                      reading poc_vccio<n>_vd ([[0]]=1.8 V, 1=3.3 V).
"""
import io

P = "generators/sheet_01_soc.py"
s = io.open(P, encoding="utf-8").read()

# 1. VCCIO rails are no longer free-standing decoupling rows: they are driven
#    through 0 R links, so the cap stays but the source is explicit.
OLD = '''    ("VCCIO1",        ["100nF"],                  "1V8/3V3 IO domain"),
    ("VCCIO2",        ["100nF"],                  "1V8/3V3 IO domain"),
    ("VCCIO3",        ["100nF"],                  "1V8/3V3 IO domain"),
    ("VCCIO4",        ["100nF"],                  "1V8/3V3 IO domain"),
    ("VCCIO5",        ["100nF"],                  "1V8/3V3 IO domain"),
    ("VCCIO6",        ["100nF"],                  "1V8/3V3 IO domain"),'''
NEW = '''    ("VCCIO1",        ["100nF"],                  "IO domain <- VCC_3V3 (0R)"),
    ("VCCIO2",        ["100nF"],                  "IO domain <- VCC_3V3 (0R)"),
    ("VCCIO3",        ["100nF"],                  "IO domain <- VCC_1V8 (0R)"),
    ("VCCIO4",        ["100nF"],                  "IO domain <- VCC_3V3 (0R)"),
    ("VCCIO5",        ["100nF"],                  "IO domain <- VCC_3V3 (0R)"),
    ("VCCIO6",        ["100nF"],                  "IO domain <- VCC_3V3 (0R)"),'''
assert s.count(OLD) == 1
s = s.replace(OLD, NEW)

# 2. Emit the 0 R links next to the analog taps, with the sourcing table.
OLD2 = '''    S.text("Analog PHY rails are filter'''
assert s.count(OLD2) == 1
NEW2 = '''    # ---- IO domain sources ------------------------------------------------
    # Each VCCIO domain is fed from a chosen rail through a 0 R. That keeps the
    # domain a BOM-selectable option: the TRM publishes no GPIO-bank -> VCCIO
    # table, only the poc_vccio<n>_vd status bits, so an unverified choice must
    # be changeable without touching layout. VCCIO3 is the one that IS pinned
    # down: TRM p1261 calls the SDMMC0 data balls "VCCIO3GPIO1b5/b6", and eMMC
    # lives on GPIO1_A*, so VCCIO3 carries the HS400 eMMC interface at 1.8 V.
    for i, (dom, src, note) in enumerate((
            ("VCCIO1", "VCC_3V3", "GPIO2/GPIO3 IO"),
            ("VCCIO2", "VCC_3V3", "IO domain"),
            ("VCCIO3", "VCC_1V8", "GPIO1: eMMC HS400 + SDIO at 1.8V"),
            ("VCCIO4", "VCC_3V3", "IO domain"),
            ("VCCIO5", "VCC_3V3", "GPIO4 IO"),
            ("VCCIO6", "VCC_3V3", "GPIO4 IO"))):
        S.series_res(src, dom, "0R", ref("R"), 40.0 + i * 30.48, 33.02)
    S.text("VCCIO3 <- VCC_1V8 is TRM-verified (GPIO1 bank = eMMC HS400 + SDIO). "
           "Others by", 40.0, 38.0, size=1.016, italic=True)
    S.text("peripheral voltage; check poc_vccio<n>_vd "
           "(0=1.8V, 1=3.3V) at bring-up.", 40.0, 41.0, size=1.016, italic=True)

    S.text("Analog PHY rails are filter'''
s = s.replace(OLD2, NEW2)
io.open(P, "w", encoding="utf-8").write(s)
print("patched: VCCIO1..6 driven through 0R links")
