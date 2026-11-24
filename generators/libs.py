"""Register every project-local symbol library once, for all sheet scripts.

Every sheet generator needs the same library registration, and forgetting it
gives a confusing `FileNotFoundError` deep inside the emitter. Importing this
module for its side effect is enough:

    import libs  # noqa: F401
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARTS = os.path.join(ROOT, "kicad", "parts")


def register():
    K.LOCAL_LIBS.clear()
    for f in sorted(os.listdir(PARTS)):
        if f.endswith(".kicad_sym"):
            K.LOCAL_LIBS[f[:-len(".kicad_sym")]] = os.path.join(PARTS, f)
    # generated libraries carry their own names
    K.LOCAL_LIBS.setdefault("ddr", os.path.join(PARTS, "ddr.kicad_sym"))
    K.LOCAL_LIBS.setdefault("small-board",
                            os.path.join(PARTS, "small-board.kicad_sym"))
    return K.LOCAL_LIBS


register()

OUT = os.path.join(ROOT, "kicad", "small-board")
PROJECT = "small-board"


def write_sheet(sch, sheet_file):
    """Write one sheet into the project directory."""
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, sheet_file)
    open(path, "w", encoding="utf-8").write(sch.render())
    return path