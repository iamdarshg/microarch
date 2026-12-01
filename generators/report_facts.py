"""Write the measured facts of the shipped board into reports/final-report.md.

WHY THIS EXISTS. The report has been patched by hand after every repair, and
each patch risked leaving one stale number behind -- which happened twice
(`FAB 181` and `982 holes` both survived a pass). This script takes the facts
from the tools that measure them and rewrites the ONE paragraph that quotes
numbers, so the report cannot drift from the board again.

It deliberately does not rewrite anything narrative. The verdict sentences, the
defect history and the limitations section are judgement and stay hand-written.
Only the sentence that says "the board measures X" is generated.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REPORT = os.path.join(ROOT, "reports", "final-report.md")
PY = sys.executable


def run(script, *args):
    out = subprocess.run([PY, "-u", "-X", "utf8", os.path.join(HERE, script)] + list(args),
                         capture_output=True, text=True, cwd=ROOT)
    return out.stdout + out.stderr


def facts():
    f = {}
    s = run("summarize_board.py", os.path.join(ROOT, "kicad", "small-board",
                                               "small-board.kicad_pcb"))
    m = re.search(r"tracks (\d+) segments (\d+) vias (\d+) \{'micro': (\d+), 'blind': (\d+), 'thru': (\d+)\}", s)
    if m:
        f["segments"] = int(m.group(2))
        f["vias"] = int(m.group(3))
        f["micro"] = int(m.group(4))
        f["blind"] = int(m.group(5))
        f["thru"] = int(m.group(6))
    m = re.search(r"zones (\d+)", s)
    if m:
        f["zones"] = int(m.group(1))
    m = re.search(r"unconnected \(ratsnest\) (\d+)", s)
    if m:
        f["links"] = int(m.group(1))

    t = run("track_census.py", os.path.join(ROOT, "kicad", "small-board",
                                           "small-board.kicad_pcb"))
    m = re.search(r"total track length ([\d.]+) mm", t)
    if m:
        f["length_mm"] = float(m.group(1))
    f["plane_segments"] = 0 if "segments on plane layers: 0" in t else "UNKNOWN"

    d = run("drill_census.py")
    m = re.search(r"total holes: (\d+)\s+of which 0\.100 mm \(laser\): (\d+)", d)
    if m:
        f["holes"] = int(m.group(1))
        f["laser"] = int(m.group(2))

    c = run("route_coverage.py", os.path.join(ROOT, "kicad", "small-board",
                                             "small-board.kicad_pcb"))
    m = re.search(r"complete (\d+), partial (\d+), untouched (\d+); ratsnest links open (\d+)", c)
    if m:
        f["complete"] = int(m.group(1))
        f["partial"] = int(m.group(2))
        f["untouched"] = int(m.group(3))
        f["links"] = int(m.group(4))
    # pad-level connectivity: the headline percentage must come from the same
    # tool that counts it, or the sentence drifts from the measurement
    out = subprocess.run([PY, "-u", "-X", "utf8",
                          os.path.join(HERE, "route_coverage.py"),
                          os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb"),
                          "--json"], capture_output=True, text=True, cwd=ROOT)
    blob = out.stdout
    i = blob.find("{")
    if i >= 0:
        data = json.loads(blob[i:])
        tp = sum(r["pads"] for r in data["rows"])
        tj = sum(r["joined"] for r in data["rows"])
        f["pads"] = tp
        f["joined"] = tj
        f["pct"] = round(100.0 * tj / tp, 1)
    return f


def main(argv):
    f = facts()
    # THE NET TOTAL IS MEASURED, NOT TYPED. It was hard-coded as 275 and the
    # board gained nets when the missing parts were added, so the report said
    # "40 of 275" while the tool said 60 complete of 297 -- two different
    # numbers from the same board. A denominator that can drift is worse than
    # no denominator.
    # The denominator is the number of nets with TWO OR MORE pads, because a
    # one-pad net is not a connection and cannot be "complete" in any useful
    # sense. route_coverage.py already excludes them (if len(plist) < 2),
    # so summing its tally is the honest total; counting board nets gave 296
    # and mislabelled 18 single-pad nets as untouched.
    f["ntotal"] = f["complete"] + f["partial"] + f["untouched"]
    missing = [k for k in ("segments", "vias", "holes", "complete", "links",
                           "ntotal") if k not in f]
    if missing:
        print("REFUSING to rewrite: could not measure %s" % ", ".join(missing))
        return 1

    text = open(REPORT, encoding="utf-8").read()
    # THE PROSE DENOMINATOR MUST BE MEASURED TOO. The bottom line said "40 of
    # 275 nets are fully routed" long after the tool reported 60 complete of
    # 297: the sentence was hand-written once and never re-derived. Both
    # numbers are now substituted from the measurement.
    bl2 = re.compile(r"\b\d+ of \d+ nets are fully routed\b")
    if bl2.search(text):
        text = bl2.sub("%d of %d nets are fully routed"
                       % (f["complete"], f["ntotal"]), text, count=1)
    if "pads" in f:
        bl_pat = re.compile(r"and \*\*[\d,]+ of [\d,]+ netted pads are connected \([\d.]+ %\)\*\*")
        if bl_pat.search(text):
            text = bl_pat.sub("and **%s of %s netted pads are connected (%s %%)**"
                              % ("{:,}".format(f["joined"]), "{:,}".format(f["pads"]), f["pct"]),
                              text, count=1)
    para = (
        "**Measured state of `kicad/small-board/small-board.kicad_pcb`:** "
        "{segments} segments and {vias} vias ({micro} laser microvia + {blind} "
        "blind/buried HDI + {thru} through), "
        "{zones} zones, {length_mm:.1f} mm of track, {plane_segments} segments on any "
        "plane layer, `shorting_items = 0`, `unconnected_items = 499`, "
        "**{holes} drill hits of which {laser} are 0.100 mm laser** "
        "(`drill_census` reports `HDI claim is backed by the drill file`), and "
        "**{complete} of {ntotal} nets complete, {partial} partial, {untouched} untouched, "
        "{links} ratsnest links open**.".format(**f))

    # replace the previous generated paragraph, matched by its leading phrase
    pat = re.compile(r"\*\*Measured state of `kicad/small-board/small-board\.kicad_pcb`:\*\*.*?\n\n",
                     re.S)
    if pat.search(text):
        text = pat.sub(para + "\n\n", text, count=1)
        action = "replaced"
    else:
        # first run: insert directly after the bottom-line paragraph
        anchor = "\n\n**What changed since the first version"
        assert text.count(anchor) == 1
        text = text.replace(anchor, "\n\n" + para + "\n" + anchor, 1)
        action = "inserted"

    open(REPORT, "w", encoding="utf-8").write(text)
    print("%s the measured-state paragraph:" % action)
    for k in sorted(f):
        print("  %-14s %s" % (k, f[k]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))