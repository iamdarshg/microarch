"""Build the priced BOM: KiCad's grouped BOM joined to LCSC prices we collected.

The point of this file is that every line carries its PRICE PROVENANCE. Three
kinds exist and they are not interchangeable:

  [LCSC]   a real LCSC part number with a real ladder price, fetched from the
           JLCPCB/LCSC library during this project
  [CAT]    a catalogue estimate from the JLCPCB passive library, per-quantity
  [MISS]   nothing found -- counted and reported, never silently priced at zero

A board's cost claim is only as good as its weakest line, so the output prints
the [MISS] count on the summary line. A BOM with 12 missing prices and a total
is a lie with a number after it.
"""
import collections
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BOM = os.path.join(ROOT, "bom", "bom-kicad.csv")
OUT_BOM = os.path.join(ROOT, "bom", "bom-priced.csv")
OUT_MD = os.path.join(ROOT, "bom", "BOM.md")
RESOLVED = os.path.join(ROOT, "work", "passives_resolved.csv")

# ref prefix -> the IC identity we actually chose, with its LCSC code and price.
# Kept as data rather than derived from the schematic because the schematic
# carries a value string, not a purchasing decision.
ICS = {
    "U1":   ("C29779896", "RK3562",              "RK3562 FCCSP-478",     11.9818),
    "U201": ("C2831669",  "MT41K512M16VRP-107IT", "FBGA-96 x16 DDR3L",    9.2750),
    "U202": ("C2831669",  "MT41K512M16VRP-107IT", "FBGA-96 x16 DDR3L",    9.2750),
    "U301": ("C2939628",  "RK809-5",              "QFN-68 PMIC",          3.0500),
    "U402": ("C80200",    "BQ25895RTWR",          "QFN-24 charger",       1.7376),
    "U403": ("C109322",   "TPS63070RNMR",         "VQFN-15 buck-boost",   0.7700),
    "U404": ("C881838",   "CW2015CHBD",           "TDFN-8 fuel gauge",    0.8045),
    "U405": ("C130085",   "TS3USB221RSER",        "UQFN-10 USB mux",      0.2800),
    # U401 WAS HUSB238 (C7471904) and had to go: it is a USB-PD SINK, so it
    # presents Rd permanently and the port can never act as a host -- which
    # contradicts the requirement that this one USB-C port support hubs.
    # TUSB320LAI is a DRP controller: PORT left open = dual role, and its ID
    # output (open drain) drives the SoC's USB30_OTG0_ID ball.
    "U401": ("C132554",   "TUSB320LAIRWBR",       "X2QFN-12 Type-C DRP",  1.3100),
    # Host VBUS had no source at all: BQ25895 CHG_PMID reached only capacitors
    # and its OTG pin was unconnected. TPS2561 makes 5 V host power real.
    "U1202": ("C140303",  "TPS2561DRCR",          "VSON-10 dual switch",  1.1000),
    "U1201": ("C138714",  "TPD4E05U06DQAR",       "USON-10 SS ESD",       0.0800),
    # IMU + magnetometer, sheet 15. Chosen over the cheaper QMI8658B +
    # MMC5603NJ pair (.79 vs .07 at qty 1) because these two have
    # mainline Linux drivers (st_lsm6dsx, bmc150_magn) and those do not.
    "U1501": ("C5122483",  "LSM6DSOETR3",          "LGA-14 6-axis IMU",   1.7730),
    "U1502": ("C171681",   "BMM150",                "WLCSP-12 mag",        1.3000),
    "U501": ("C499918",   "KLM8G1GETF-B041",      "FBGA-153 8GB eMMC",   21.1000),
    "U601": ("C5248079",  "AP6256",               "QFN-44 Wi-Fi5+BT",     8.3583),
    # U701 is the ONE part with no LCSC code anywhere in the catalogue, verified by
    # searching HT-HC01 / MM6108 / NRC7394 / NRC7292 / 802.11ah under every spelling:
    # every hit is stock 0. PCBWay confirmed by email that neither the Taixin IC nor
    # the TX-AH module can be sourced. It must be bought direct or from AliExpress
    # (HC01P V2 Rs 895.54 / 864.64; HT-HC01 V2 Rs 1,794.54), so the code column says
    # ORDER-DIRECT rather than carrying a number that cannot be ordered.
    "U701": ("ORDER-DIRECT", "HT-HC01-V2 (MM6108)",
             "HaLow module - not in LCSC, buy direct/AliExpress", 11.9000),
    "U801": ("C7519",     "USBLC6-2SC6",           "SOT-23-6 ESD",         0.1500),
    "U1101": ("C910544",  "MAX98357AETE+T",       "TQFN-16 amp",          1.2575),
    # The PDM microphone (U1102, C3171752) was removed when the brief's I2S option
    # was added: both capsules are 3.5x2.7 bottom-port and the board has only
    # 19-20 % free area, in slivers too small for either, so they compete for the
    # same physical space and only one can be fitted. The I2S path is the one the
    # brief names, so the I2S part wins.
    "U1103": ("C5656610", "ICS-43434",            "LGA-6 I2S mic",        4.2600),
    "U203": ("C34771",    "TPS51200DRCR",         "VSON-10 VTT",          0.4759),
    "J901": ("C262671",   "AFC01-S30FCA-00",      "FPC-30 0.5mm",         0.1500),
    "J1001": ("C262668",  "AFC01-S22FCA-00",      "FPC-22 0.5mm",         0.1600),
    "J401": ("C165948",   "TYPE-C-31-M-12",       "USB-C 16P",            0.2500),
    "J402": ("C160352",   "B2B-PH-SM4-TB",        "JST-PH 2P",            0.2800),
    "J1101": ("C160352",  "B2B-PH-SM4-TB",        "JST-PH 2P",            0.2800),
    "J601": ("C88374",    "U.FL-R-SMT-1(80)",     "U.FL",                 0.1039),
    "J701": ("C88374",    "U.FL-R-SMT-1(80)",     "U.FL",                 0.1039),
    # PCIe + 16 GPIO leave the main board on a 40-pin 0.5mm FPC to the
    # daughterboard (user m11544/m11558: "pcie and gpio maybe connected using
    # a ribbon cable ... only gpio and pcie for daughter"). 40 pins because the
    # fixed pinout needs 4 SuperSpeed lanes + PERST#/CLKREQ#/WAKE# + refclk
    # pair + 4 power/ground pairs + 16 EXP_GPIO.
    "J1201": ("C262674",  "AFC01-S40FCA-00",      "40P FPC PCIe+GPIO",    0.2200),
    # Debug UART as a real header rather than test pads (user m11496: "Debug
    # UART header Bootloader and kernel debugging Essential"). 4x THT 1.27mm.
    "J1301": ("C5372827", "PZ127-1-04-Z",         "1x4 1.27mm header",    0.0523),
    # SW401 is the power button; maskrom recovery is a SECOND switch with the
    # opposite pull (RECOVERY_N is already 10k down, so this button pulls it up
    # through 1k) -- user m11496 "Recovery/MaskROM button ... Essential".
    "SW1301": ("C318884", "TS-1187A-B-A-B",       "recovery button",      0.0198),
    "Y101": ("C20623606", "SX20Y024000BI1T001",   "24MHz crystal",        0.1000),
    "Y301": ("C32346",    "X32252768MSB4SI",      "32.768kHz",            0.0700),
    "Y601": ("C20623606", "SX20Y037400BI1T001",   "37.4MHz crystal",      0.0761),
    "SW401": ("C318884",  "TS-1187A-B-A-B",       "tact switch",          0.0200),
    "D101": ("C2286",     "KT-0603R",             "0603 red LED",         0.0140),
}

# passive catalogue prices, USD each at 100+ (JLCPCB library, qty 100 column)
PASSIVE = {
    "0402": 0.0021, "0603": 0.0028, "0805": 0.0045, "1206": 0.0090,
}


def load_resolved(path=RESOLVED):
    """(value, package) -> resolved LCSC line, produced by resolve_passives.ps1.

    A catalogue-estimate line cannot be quoted by an assembler, so once a real
    in-stock part has been resolved for a passive value it must SUPERSEDE the
    estimate. Keyed on (value, package) because the same value exists in two
    packages on this board (10uF is both 0603 and 0805) and they are different
    parts. Missing file is not an error - the BOM still has to build - but the
    summary then says how many lines fell back to an estimate.
    """
    out = {}
    if not os.path.exists(path):
        return out
    for row in csv.DictReader(open(path, encoding="utf-8-sig")):
        code = (row.get("lcsc") or "").strip()
        if not re.match(r"^C\d{4,9}$", code):
            continue
        out[(row["value"].strip(), row["pkg"].strip())] = row
    return out


def passive_price(footprint):
    m = re.search(r"_(0402|0603|0805|1206)_", footprint)
    return PASSIVE.get(m.group(1) if m else "", None)


def passive_pkg(footprint):
    m = re.search(r"_(0402|0603|0805|1206)_", footprint)
    return m.group(1) if m else None


def main():
    rows = list(csv.DictReader(open(BOM, encoding="utf-8")))
    resolved = load_resolved()
    out = []
    total = 0.0
    missing = 0
    still_cat = 0
    subs = 0
    for row in rows:
        refs = [r for r in row["Refs"].split(",") if r]
        qty = int(row["Qty"])
        dnp = row["DNP"].strip().upper() in ("DNP", "1", "TRUE", "YES")
        value = row["Value"]
        fp = row["Footprint"]

        code, mpn, desc, unit = "", "", "", None
        for r in refs:
            if r in ICS:
                code, mpn, desc, unit = ICS[r]
                break

        # These 0805 positions cannot use the mA-rated catalogue substitutes.
        # Keep them on purchasing hold until replacement lands and placement pass.
        normalized_refs = [ref.strip().upper() for ref in refs]
        for ref in normalized_refs:
            interval = re.fullmatch(r"L(\d+)\s*[-–]\s*L?(\d+)", ref)
            if interval:
                low, high = sorted(map(int, interval.groups()))
                if low <= 402 and high >= 401:
                    raise ValueError("L401/L402 must not be hidden in a BOM range")
        held = {"L401", "L402"}.intersection(normalized_refs)
        if held:
            if len(held) != 1 or len(refs) != 1 or qty != 1:
                raise ValueError("L401/L402 must be isolated in the purchase BOM")
            missing += 1
            if dnp or value.strip().upper() == "DNP":
                raise ValueError("L401/L402 are required and cannot be marked DNP")
            ref = normalized_refs[0]
            out.append({
                "Refs": ref, "Qty": qty, "Value": value, "MPN": "",
                "LCSC": "[HOLD]",
                "Desc": "power inductor; replacement placement pending",
                "DNP": "", "UnitUSD": "", "ExtUSD": "",
            })
            continue

        # A DNP line is a documented do-not-populate position: two antenna
        # matching elements and two RF tuning inductors. It is not purchased, so
        # it must not be resolved to a part or counted in the total - the first
        # version left them tagged with the value "DNP", which reads as a part
        # called DNP. The flag lives in the DNP column on most rows but the two
        # DNP *values* carry it in the Value column, so both are checked.
        if dnp or value.strip().upper() == "DNP":
            out.append({
                "Refs": ",".join(refs), "Qty": qty, "Value": value,
                "MPN": "", "LCSC": "", "Desc": "do not populate", "DNP": "DNP",
                "UnitUSD": "0.0000", "ExtUSD": "0.0000",
            })
            continue

        if unit is None:
            pkg = passive_pkg(fp)
            r = resolved.get((value, pkg)) if pkg else None
            if r:
                code = r["lcsc"]
                mpn = r["mpn"]
                desc = "%s %s" % (pkg, "passive")
                unit = float(r["usd"]) if r["usd"] else passive_price(fp)
                if "substituted" in (r.get("note") or ""):
                    subs += 1
            else:
                unit = passive_price(fp)
                if unit is not None:
                    code, mpn, desc = "[CAT]", value, "passive (estimate)"
                    still_cat += 1
        if unit is None and "TestPoint" in fp:
            # A test pad is bare copper on the board, not a purchased part.
            code, mpn, desc, unit = "[PAD]", value, "test pad (no part)", 0.0
        if unit is None:
            missing += 1
            code, mpn, desc, unit = "[MISS]", value, fp, 0.0

        ext = unit * qty
        total += ext
        out.append({
            "Refs": ",".join(refs), "Qty": qty, "Value": value,
            "MPN": mpn, "LCSC": code, "Desc": desc, "DNP": "DNP" if dnp else "",
            "UnitUSD": "%.4f" % unit, "ExtUSD": "%.4f" % ext,
        })

    with open(OUT_BOM, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["Refs", "Qty", "Value", "MPN", "LCSC",
                                           "Desc", "DNP", "UnitUSD", "ExtUSD"])
        w.writeheader()
        w.writerows(out)

    inr = 84.0          # planning rate; the quote is what settles it
    print("lines %d   parts %d   DNP lines %d   unpriced lines %d"
          % (len(out), sum(r["Qty"] for r in out),
             sum(1 for r in out if r["DNP"]), missing))
    print("lines still on a catalogue ESTIMATE (no purchasable part): %d" % still_cat)
    print("lines carrying a documented substitution: %d" % subs)
    print("components USD %.2f  = INR %.0f at %.0f"
          % (total, total * inr, inr))

    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("# Bill of materials\n\n")
        fh.write("Prices are LCSC/JLCPCB catalogue, quantity-100 column, "
                 "exclusive of PCBA fees and assembly labour.\n\n")
        fh.write("| Qty | Value | MPN | LCSC | Package | DNP | Unit USD | Ext USD |\n")
        fh.write("|---|---|---|---|---|---|---|---|\n")
        for r in out:
            fh.write("| %d | %s | %s | %s | %s | %s | %s | %s |\n"
                     % (r["Qty"], r["Value"], r["MPN"], r["LCSC"], r["Desc"],
                        r["DNP"], r["UnitUSD"], r["ExtUSD"]))
        fh.write("\n**Components USD %.2f / INR %.0f** (%d unpriced lines)\n"
                 % (total, total * inr, missing))
    print("wrote", OUT_BOM)
    print("wrote", OUT_MD)
    return 0


if __name__ == "__main__":
    sys.exit(main())

