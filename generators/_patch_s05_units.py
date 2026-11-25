"""One-shot: sheet 05 uses the split eMMC symbol (unit 1 = 33 real pins,
unit 2 = the 120 NC/RFU balls that exist only to keep pad numbering 1:1)."""
import io

P = "generators/sheet_05_emmc.py"
s = io.open(P, encoding="utf-8").read()

OLD_HEAD = '''EMMC = "KLM8G1GETF:KLM8G1GETF-B041"
EMMC_FP = "KLM8G1GETF:FBGA-153_L13.0-W11.5-P0.50_KLMAG1JETD-B041"'''
NEW_HEAD = '''EMMC = "emmc:KLM8G1GETF-B041"
EMMC_FP = "KLM8G1GETF:FBGA-153_L13.0-W11.5-P0.50_KLMAG1JETD-B041"'''
assert s.count(OLD_HEAD) == 1
s = s.replace(OLD_HEAD, NEW_HEAD)

OLD = '''    em = Part(S, EMMC, "U501", "KLM8G1GETF-B041", 300.0, 150.0,
              footprint=EMMC_FP,
              description="8GB eMMC 5.1, HS400, VCC 3.3V / VCCQ 1.8V")
    em.global_nets.update({"%s" % n for n in SIG.values()})
    pnames = K.pin_names("KLM8G1GETF", "KLM8G1GETF-B041")
    nc = [b for b, n in pnames.items() if n == "NC"]
    nc += RFU
    em.wire(dict(SIG, **{b: "VCC_1V8" for b in VCCQ},
                 **{b: "VCC_3V3" for b in VCC},
                 **{b: "VCC_3V3" for b in VDDF},
                 **{b: "EMMC_VDDI" for b in VDDI},
                 **{b: "GND" for b in VSS}),
            nc=tuple(nc))'''
NEW = '''    em = Part(S, EMMC, "U501", "KLM8G1GETF-B041", 250.0, 120.0, unit=1,
              footprint=EMMC_FP,
              description="8GB eMMC 5.1, HS400, VCC 3.3V / VCCQ 1.8V")
    em.global_nets.update({"%s" % n for n in SIG.values()})
    em.wire(dict(SIG, **{b: "VCC_1V8" for b in VCCQ},
                 **{b: "VCC_3V3" for b in VCC},
                 **{b: "VCC_3V3" for b in VDDF},
                 **{b: "EMMC_VDDI" for b in VDDI},
                 **{b: "GND" for b in VSS}))

    # Unit 2 holds the 120 NC/RFU balls. They must exist as pins so the symbol
    # covers all 153 pads (a BGA pad with no pin cannot be routed), but drawing
    # them at 2.54 mm pitch made a 300 mm body of nothing but no-connect marks.
    # At 1.27 mm it is 81 mm -- still large, so it is parked at the page edge and
    # no-connected in one pass.
    em2 = Part(S, EMMC, "U501", "KLM8G1GETF-B041", 500.0, 240.0, unit=2,
               footprint=EMMC_FP)
    em2.wire({}, nc=tuple(sorted(em2.pins)))'''
assert s.count(OLD) == 1
s = s.replace(OLD, NEW)

OLD2 = '''    S.section("8 GB eMMC  (Samsung KLM8G1GETF-B041, eMMC 5.1, FBGA-153)",
              40.0, 32.0)'''
NEW2 = '''    S.section("8 GB eMMC  (Samsung KLM8G1GETF-B041, eMMC 5.1, FBGA-153)",
              180.0, 32.0)
    S.text("Unit 2 at right holds the 120 NC/RFU balls; it exists so the symbol",
           470.0, 190.0, size=1.016, italic=True)
    S.text("covers every pad. No-connect marks, no wiring.",
           470.0, 194.0, size=1.016, italic=True)'''
assert s.count(OLD2) == 1
s = s.replace(OLD2, NEW2)

# VDDI label was removed from the map path already; the support-passives row
# still refers to the VDDI ball, so keep RFU out of the text-only constants.
io.open(P, "w", encoding="utf-8").write(s)
print("patched: sheet 05 uses emmc: with unit 1 + unit 2")
