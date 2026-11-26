"""One route attempt: export DSN, inject the laser microvia, run freerouting.

WHY A PIPELINE RATHER THAN THREE COMMANDS

The previous three attempts each lost a step:

  * `export_dsn.py` tried to declare microvias through
    `ds.m_ViasDimensionsList`, which KiCad ignores -- it writes a byte-identical
    `(via ...)` clause from the board's own design settings, so microvias cannot
    be declared from `pcbnew` at all;
  * `export_dsn_priority.py` calls `ExportSpecctraDSN`, which OVERWROTE the DSN
    that `dsn_microvia.py` had already patched, silently reverting the board to
    through-vias only. Nothing complained: the export succeeded and the file
    was a valid DSN, just without the via class the 0.5 mm ring needs.

So the order is fixed here: export, then patch, then **assert the patch is
present in the file the router will read**, then run. The assert is the point --
without it this pipeline is the same trap with more steps.

GEOMETRY, so a fail is diagnosable rather than mysterious

  RK3562: 478 balls, 0.50 mm pitch inner / 0.65 mm outer, 0.24 mm pads
  gap between pads          0.26 mm
  through-via needs         0.20 dia + 2 x 0.09 clearance = 0.38 mm   -> IMPOSSIBLE
  laser microvia            0.20 dia + 2 x 0.09 = 0.38 mm              -> also
                                                                        impossible
                                                              BETWEEN pads
  BUT via-in-pad puts the via INSIDE the 0.24 mm pad, so no lateral clearance
  is needed at all: a 0.20 mm via with a 0.10 mm drill leaves a 0.05 mm ring
  against its own drill, which is exactly what the HDI stackup in
  `docs/stackup-and-impedance.md` specifies. That is why the padstack added here
  is `Via[0-1]_200:100_um` -- 0.20 mm diameter, 0.10 mm drill, F.Cu to In1.Cu
  only, because the outer prepreg is 0.10 mm.

FREEROUTING'S FANOUT IS THE BOTTLENECK, NOT THE ROUTER

Measured on this board: pass 1 fans out 1259 of ~1447 SMD pins; the following
optimization passes then churn (353-763 pins re-fanned, 236-252 "not routed")
without converging, at 4-10 min per pass. That observed plateau is recorded in
`reports/routing-status.md` rather than being called success. `-mp 1` is kept
because with `-mp 2+` the session file is written only after the final pass, so
an interrupted run loses every pass.
"""
import os
import re
import subprocess
import sys
import threading
import time

try:
    import psutil                      # not installed in the KiCad python
except Exception:
    psutil = None

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
JAR = r"D:\CodeProjects\drone-arm\.temp\freerouting-2.4.1.jar"
FRCLI = os.path.join(ROOT, "work", "fr-cli", "freerouting-cli.exe")
PCB = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")
DSN = os.path.join(ROOT, "work", "board.dsn")
SES = os.path.join(ROOT, "work", "board.ses")
LOG = os.path.join(ROOT, "work", "route.log")
VIA_NAME = "Via[0-1]_200:100_um"


def run(cmd, **kw):
    p = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if p.returncode != 0:
        print("FAILED: %s" % " ".join(cmd[:3]))
        print(p.stdout[-3000:])
        print(p.stderr[-3000:])
        sys.exit(1)
    return p.stdout


def main(argv):
    passes = argv[0] if argv else "1"
    threads = argv[1] if len(argv) > 1 else "4"

    print("1/4 exporting DSN from %s" % os.path.basename(PCB))
    run([sys.executable, "-X", "utf8",
         os.path.join(HERE, "export_dsn_priority.py"), PCB, DSN])

    print("2/4 injecting microvia padstack")
    run([sys.executable, "-X", "utf8",
         os.path.join(HERE, "dsn_microvia.py"), DSN])

    # THE ASSERT THAT MAKES THIS PIPELINE WORTH HAVING.
    with open(DSN, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    if ('(padstack "%s"' % VIA_NAME) not in text:
        print("ASSERT FAILED: the padstack is not in the DSN after patching")
        return 3
    m = re.search(r"\(via((?:\s+\"[^\"]+\")+)\s*\)", text)
    if not m or VIA_NAME not in m.group(1):
        print("ASSERT FAILED: the via class list does not name %s" % VIA_NAME)
        return 3
    print("   verified: %s is in the via list" % VIA_NAME)

    if os.path.exists(SES):
        os.remove(SES)

    # THE NATIVE CLI, NOT THE JVM. Measured on this board: the JVM at -Xmx620m
    # sits at 930-985 MB RSS and at -Xmx950m/1000m at 1193-1365 MB, i.e. the
    # heap flag sets the peak and the user's 1.2 GB cap is breached by the
    # launcher, not the board. freerouting 2.6.0 ships a native
    # `freerouting-cli.exe` with no JVM at all: 63-146 MB RSS for the same
    # work. It accepts the same flag subset, and it also PRINTS the BGA escape
    # diagnostics (`committed 0/71 escapes (71 rejected by DRC)`) that the JVM
    # never showed -- which is how three separate via defects became visible.
    if not os.path.exists(FRCLI):
        print("ASSERT FAILED: %s not found" % FRCLI)
        return 3
    print("3/4 routing with the native CLI: %s passes, %s threads"
          % (passes, threads))
    t0 = time.time()
    peak = [0]

    def watch(proc):
        """Peak RSS, so the 1.2 GB budget is measured rather than assumed.

        psutil is not installed in the KiCad python, so this falls back to
        Get-Process. If neither works the run still proceeds and simply reports
        no peak -- a missing measurement must not block the routing.
        """
        while proc.poll() is None:
            try:
                if psutil is not None:
                    rss = psutil.Process(proc.pid).memory_info().rss / 1e6
                    peak[0] = max(peak[0], rss)
                else:
                    out = subprocess.run(
                        ["powershell", "-NoProfile", "-Command",
                         "(Get-Process -Id %d).WorkingSet64" % proc.pid],
                        capture_output=True, text=True, timeout=20)
                    if out.returncode == 0 and out.stdout.strip():
                        peak[0] = max(peak[0],
                                      float(out.stdout.strip()) / 1e6)
            except Exception:
                pass
            time.sleep(3.0)

    # USE THE SHORT FLAGS. The CLI documents `-mp` / `-mt` and its own `--help`
    # suggests `--router.autorouter.max_passes` as the modern spelling, but that
    # namespace does not exist in this build: scanning all 26 815 classes in
    # freerouting-executable.jar (`generators/fr_keys.py`) finds only
    #     router.autoroute_pass, router.java, router.max_passes, router.max_threads
    # so `--router.autorouter.max_passes=N` was accepted and IGNORED, and the
    # router ran its default 20 autoroute passes. That is why runs 5-8 spent
    # 2.5-4 hours in autoroute with no session file: the pass limit was never
    # applied. `-mp` is the flag that works.
    with open(LOG, "w", encoding="utf-8") as lf:
        proc = subprocess.Popen(
            [FRCLI, "-de", DSN, "-do", SES,
             "-mp", str(passes),
             "-mt", str(threads),
             "-l", "en"],
            stdout=lf, stderr=subprocess.STDOUT)
        th = threading.Thread(target=watch, args=(proc,), daemon=True)
        th.start()
        proc.wait()
    print("   %.1f min, peak RSS %.0f MB" % ((time.time() - t0) / 60.0,
                                             peak[0]))
    if peak[0] > 1200:
        print("   WARNING: peak exceeded the 1.2 GB budget")

    print("4/4 result")
    if not os.path.exists(SES):
        print("   NO SESSION FILE -- the router did not finish a pass")
        return 2
    print("   session file %.0f KB" % (os.path.getsize(SES) / 1024.0))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))