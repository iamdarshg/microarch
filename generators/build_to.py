"""Build the board to a chosen output path, so an open pcbnew session is safe.

`make_pcb.py` writes to the live board path. The user has pcbnew open on that
file, so overwriting it underneath them would silently discard their view and
leave their in-memory copy diverged from disk. This wrapper drives the same
pipeline and writes wherever it is told.

    python -X utf8 generators/build_to.py work\floor2.kicad_pcb [--no-refine]
                                                     [--iters N] [--seed N]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import make_pcb                                                    # noqa: E402

argv = sys.argv[1:]
if not argv:
    print("usage: build_to.py <out.kicad_pcb> [pipeline options]")
    sys.exit(2)
out = argv[0]
if not os.path.isabs(out):
    out = os.path.join(os.path.dirname(HERE), out)
make_pcb.OUT = out
print("out: %s" % out, flush=True)
sys.exit(make_pcb.main(argv[1:]))