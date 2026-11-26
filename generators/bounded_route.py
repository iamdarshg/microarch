"""Route a COPY of the DSN with a hard wall-clock bound, so it must finish.

WHY THIS EXISTS

The main run (`route.py`) enters freerouting's autoroute stage and then produces
no log output for hours: the session file is written only after the whole
pipeline, so an unbounded run is an all-or-nothing bet. Measured on
2026-11-26: fanout finished at 05:16 (1287 s), autoroute then consumed 2.5
hours of CPU with zero further log lines.

freerouting has no "stop after N minutes and write what you have" flag on this
build, but the optimizer is a separate stage from autoroute and the session file
is written when the process ends normally. So the practical bound is to run
several SHORTER attempts with a lower pass count and take the first one that
writes a `.ses`, rather than gambling one multi-hour run.

This script does that: it copies `board.dsn` (so the main run is untouched),
runs the CLI with a caller-chosen pass count, kills it at the deadline, and
reports whether a session file landed. It never touches the main board.

Usage:
    python bounded_route.py <minutes> [passes] [threads] [tag]
"""
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WORK = os.path.join(ROOT, "work")
FRCLI = os.path.join(WORK, "fr-cli", "freerouting-cli.exe")


def main(argv):
    minutes = float(argv[0]) if argv else 20.0
    passes = argv[1] if len(argv) > 1 else "1"
    threads = argv[2] if len(argv) > 2 else "8"
    tag = argv[3] if len(argv) > 3 else "b"

    src = os.path.join(WORK, "board.dsn")
    dsn = os.path.join(WORK, "board_%s.dsn" % tag)
    ses = os.path.join(WORK, "board_%s.ses" % tag)
    log = os.path.join(WORK, "route_%s.log" % tag)

    if not os.path.exists(src):
        print("no DSN at %s" % src)
        return 2
    shutil.copyfile(src, dsn)
    if os.path.exists(ses):
        os.remove(ses)

    # The via padstack must survive the copy (it is in the file, so a byte copy
    # is enough, but verify rather than assume).
    with open(dsn, encoding="utf-8", errors="replace") as fh:
        head = fh.read(200000)
    if "Via[0-1]_200:100_um" not in head:
        print("WARNING: microvia padstack not found in the copied DSN")

    print("bounded route: %.0f min, %s pass(es), %s thread(s), tag '%s'"
          % (minutes, passes, threads, tag))
    t0 = time.time()
    with open(log, "w", encoding="utf-8") as lf:
        proc = subprocess.Popen(
            [FRCLI, "-de", dsn, "-do", ses,
             "--router.autorouter.max_passes=" + passes,
             "--router.max_threads=" + threads,
             "-l", "en"],
            stdout=lf, stderr=subprocess.STDOUT)

        deadline = t0 + minutes * 60.0
        while proc.poll() is None:
            if time.time() > deadline:
                print("   deadline reached -- stopping the router")
                # PID-scoped kill. Never by image name: a sibling agent runs its
                # own router on this machine.
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/F"],
                               capture_output=True)
                break
            time.sleep(5.0)

    took = (time.time() - t0) / 60.0
    ok = os.path.exists(ses) and os.path.getsize(ses) > 1000
    print("   %.1f min, session file %s"
          % (took, ("%.1f KB" % (os.path.getsize(ses) / 1024.0)) if ok
             else "NOT written"))
    if ok:
        print("   USE: python import_ses.py %s" % ses)
        return 0
    print("   no session file -- this attempt produced nothing")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))