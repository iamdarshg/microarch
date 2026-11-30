"""Insert the microphone scope change into reports/final-report.md section 5 item 1.

Background: the brief asks for an "I2S speaker amp and optional digital microphone
connector". The speaker amp exists. The mic was a PDM capsule (MMICT390200012),
which is not I2S; it was replaced by a true I2S part (ICS-43434, C5656610) on
I2S1_M1. Removing the PDM capsule was forced by area - both capsules are
3.5 x 2.7 mm bottom-port parts competing for one legal site - and the brief's
external microphone CONNECTOR is still not implemented. That is an open gap and
the report has to say so.
"""
import io

P = r"D:\CodeProjects\small-board\reports\final-report.md"

ANCHOR = "   rather than shipped.\n"

NEW = ANCHOR + """   **A scope change to state plainly:** the brief asks for an "I2S speaker amp and
   optional digital microphone connector". The speaker amp is there (MAX98357A ->
   `SPK_P`/`SPK_N` on the JST PH). The microphone was a **PDM capsule**
   (`MMICT390200012`), which is not I2S; it has been replaced by a true **I2S**
   part (`ICS-43434`, LCSC C5656610) on `I2S1_M1`, a 1.8 V bank because `VCCIO3`
   ties to `VCC_1V8` through R108. **Removing the PDM capsule was forced by
   area** - both capsules are 3.5 x 2.7 mm bottom-port parts competing for one
   legal site, and `generators/place_free.py` finds no site that holds both. So
   the board carries **one** microphone, and the brief's *external* digital
   microphone connector is **still not implemented**. That is an open gap, not a
   completed requirement.
"""


def main():
    s = io.open(P, encoding="utf-8").read()
    assert s.count(ANCHOR) == 1, "anchor count %d" % s.count(ANCHOR)
    io.open(P, "w", encoding="utf-8", newline="\n").write(s.replace(ANCHOR, NEW))
    print("inserted the microphone scope change")


if __name__ == "__main__":
    main()