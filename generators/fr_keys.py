"""Every configurable key in this freerouting build, by searching its classes.

The `--help` output lists only legacy short flags, and warns that `-mp` is
deprecated in favour of `--router.autorouter.max_passes`, so a dotted-property
namespace clearly exists but is undocumented. Guessing a key name is expensive
here: an unknown key is either silently ignored (another 2 hours of fanout that
achieves nothing) or aborts the run. This dumps the candidate keys out of the
class files instead.

It searches for the shapes a Java settings key takes in practice:
  * `router.something.thing`            (dotted path)
  * `something_thing` inside a *Settings class
  * string constants near the word "fanout"
"""
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EXE = os.path.join(ROOT, "work", "fr-cli", "freerouting-cli.exe")
APPDIR = os.path.join(os.environ.get("LOCALAPPDATA", ""), "freerouting", "app")

MINLEN = 6
MAXLEN = 48


def jars():
    out = []
    for base in (os.path.dirname(APPDIR),):
        for dirpath, _, files in os.walk(base):
            for f in files:
                if f.endswith(".jar"):
                    out.append(os.path.join(dirpath, f))
    return out


def main(argv):
    want = (argv[0] if argv else "fanout").lower().encode()
    found_dotted = set()
    found_near = set()
    for j in jars():
        print("jar: %s" % j)
        try:
            z = zipfile.ZipFile(j)
        except Exception as e:
            print("  %s" % e)
            continue
        names = [n for n in z.namelist() if n.endswith(".class")]
        print("  %d classes" % len(names))
        for n in names:
            try:
                data = z.read(n)
            except Exception:
                continue
            low = data.lower()
            # Any dotted lowercase path that looks like a settings key.
            for m in re.finditer(rb"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*){2,}", data):
                s = m.group(0).decode("ascii", "replace")
                if MINLEN <= len(s) <= MAXLEN:
                    found_dotted.add(s)
            # Printable ASCII runs containing the word of interest.
            if want in low:
                w = want.decode("ascii", "replace")
                for m in re.finditer(rb"[ -~]{%d,%d}" % (MINLEN, MAXLEN), data):
                    s = m.group(0).decode("ascii", "replace").strip()
                    if w in s.lower():
                        found_near.add(s)

    print("\n--- dotted keys mentioning 'router' (%d) ---"
          % len([k for k in found_dotted if "router" in k]))
    for k in sorted(k for k in found_dotted if "router" in k):
        print("  " + k)
    print("\n--- printable strings containing '%s' (%d) ---"
          % (want.decode(), len(found_near)))
    for k in sorted(found_near)[:60]:
        print("  " + k)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))