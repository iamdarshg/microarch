"""Which router settings does this freerouting build actually expose?

WHY THIS EXISTS

freerouting's fanout stage never converges on this board (15 passes at ~9 min
each, oscillating 48-57 unrouted pins), and the session file is written only
after the whole pipeline finishes -- so a run that plateaus produces nothing at
all. The CLI's `--help` lists only the legacy short flags and says `-mp` is
deprecated in favour of `--router.autorouter.max_passes`, which implies a whole
dotted-property namespace exists but is not documented.

Guessing a property name is not acceptable: an unknown `--router.x.y` may be
silently ignored (so the run wastes another two hours) or may abort. So this
lists every property name the build actually knows, straight out of the jar's
class files.
"""
import os
import re
import subprocess
import sys
import zipfile


def jar_path():
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    return os.path.join(root, "work", "fr-cli", "freerouting-cli.exe")


def main(argv):
    exe = jar_path()
    print("exe: %s (%d MB)" % (exe, os.path.getsize(exe) // 1048576))
    # The CLI build is a jpackage bundle: the real classes live in the jar that
    # sits inside it, or beside it. Try both.
    jars = []
    for base in (os.path.dirname(exe),):
        for dirpath, _, files in os.walk(base):
            for f in files:
                if f.endswith(".jar"):
                    jars.append(os.path.join(dirpath, f))
    app = os.path.join(os.environ.get("LOCALAPPDATA", ""), "freerouting", "app")
    for dirpath, _, files in os.walk(app):
        for f in files:
            if f.endswith(".jar"):
                jars.append(os.path.join(dirpath, f))
    print("jars found: %d" % len(jars))

    pat = re.compile(rb"router\.[a-z0-9_.]+")
    found = set()
    for j in jars:
        try:
            with zipfile.ZipFile(j) as z:
                for n in z.namelist():
                    if not n.endswith(".class"):
                        continue
                    data = z.read(n)
                    if b"router." not in data:
                        continue
                    for m in pat.finditer(data):
                        found.add(m.group(0).decode("ascii", "replace"))
        except Exception as e:
            print("  %s: %s" % (os.path.basename(j), e))

    keys = sorted(k for k in found if 8 < len(k) < 60)
    print("\n%d router.* property names\n" % len(keys))
    for k in keys:
        print("  " + k)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))