"""Merge one routed region's copper into a board by TEXT splicing, not pcbnew.

WHY TEXT AND NOT pcbnew
-----------------------
Adding ~90 segments and ~36 vias through the pcbnew SWIG wrapper, then saving,
dies with exit code 1 on this board (measured on `merge_one.py gpio`: prints its
plan, then exits without saving; `merge_regions.py` died the same way with
-1073741819). The chained routing loop therefore reported `adding 91 segments` for
three regions while the running board's MD5 stayed at its base value
(28EF19C8B90AEAA765F6ECB8E6B496F4) -- the copper was discarded every time and the
DRC that followed measured the base board.

A `kicad_pcb` is a plain s-expression, and both files come from the same KiCad 9
writer, so a splice is a mechanical operation this project can verify exactly:
count the blocks before, count them after, and re-read the result.

WHAT IS COPIED
  * every `(segment ...)` whose net the target has
  * every `(via ...)` likewise, one per position (the router emits co-located
    duplicates: on gpio, (9.42, 16.57) carried VDDA_0V9 at 0.20/0.10 and
    0.35/0.15)
SKIPPED, each for a stated reason:
  * GND -- poured on four layers and tied by stitching vias, so a routed GND
    segment adds no connectivity but does add a way to short
  * GFENCE_* / XFENCE_* -- the per-pad ground fence and the per-prior-region
    fence; they exist only inside a region file and the real net already owns
    that copper on the target
  * any net the target does not have (a stale name would create a net from
    nothing)

NETS ARE MATCHED BY NAME (net ids are per-file), and the emitted block is given a
fresh uuid so a merge is idempotent under `--force` only by intent, never by
accident: the caller decides.

Usage:
    python -X utf8 generators/splice_region.py <region> <target.kicad_pcb> [--dry]
"""
import os
import re
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DIR = os.path.join(ROOT, "work", "regions")
SKIP = ("GND",)


def blocks(text, keyword):
    """Yield (start, end) spans of every balanced `(keyword ...)` form."""
    out = []
    pat = re.compile(r"\n[ \t]*\(" + keyword + r"\b")
    for m in pat.finditer(text):
        i = text.index("(", m.start())
        depth = 0
        j = i
        inq = False
        while j < len(text):
            c = text[j]
            if inq:
                if c == "\\":
                    j += 1
                elif c == '"':
                    inq = False
            else:
                if c == '"':
                    inq = True
                elif c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                    if depth == 0:
                        out.append((m.start() + 1, j + 1))
                        break
            j += 1
    return out


def net_map(text):
    """net id -> name, from the `(net N "name")` declarations."""
    d = {}
    for m in re.finditer(r'\(net (\d+) "([^"]*)"\)', text):
        d[int(m.group(1))] = m.group(2)
    return d


def body_net(chunk, ids):
    m = re.search(r"\(net (\d+)\)", chunk)
    if not m:
        return None
    return ids.get(int(m.group(1)))


def pos(chunk):
    m = re.search(r"\(at ([\-\d.]+) ([\-\d.]+)\)", chunk)
    return (float(m.group(1)), float(m.group(2))) if m else None


def layer_of(chunk):
    m = re.search(r'\(layer "([^"]+)"\)', chunk)
    return m.group(1) if m else None


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    region, target_path = argv[0], argv[1]
    dry = "--dry" in argv

    src_path = os.path.join(DIR, region + "_routed.kicad_pcb")
    if not os.path.exists(src_path):
        print("%s: no routed file" % region)
        return 1
    src = open(src_path, encoding="utf-8").read()
    tgt = open(target_path, encoding="utf-8").read()

    src_ids = net_map(src)
    tgt_ids = net_map(tgt)
    name2id = {v: k for k, v in tgt_ids.items()}
    have = set(name2id)

    picked, skipped_unknown, skipped_fence, skipped_gnd = [], set(), 0, 0
    seen_via = set()
    for kind in ("segment", "via"):
        for a, b in blocks(src, kind):
            chunk = src[a:b]
            net = body_net(chunk, src_ids)
            if net is None:
                continue
            if net in SKIP:
                skipped_gnd += 1
                continue
            if net.startswith(("GFENCE", "XFENCE")):
                skipped_fence += 1
                continue
            if net not in have:
                skipped_unknown.add(net)
                continue
            if kind == "via":
                p = pos(chunk)
                key = (round(p[0], 3), round(p[1], 3), net) if p else None
                if key in seen_via:
                    continue
                seen_via.add(key)
            # rewrite the net id to the target's id and give it a fresh uuid
            chunk = re.sub(r"\(net \d+\)", "(net %d)" % name2id[net], chunk, count=1)
            chunk = re.sub(r'\(uuid "[^"]*"\)', '(uuid "%s")' % uuid.uuid4(), chunk)
            picked.append(chunk)

    print("%-8s %d blocks picked, %d GND skipped, %d fence skipped%s"
          % (region, len(picked), skipped_gnd, skipped_fence,
             ("  unknown nets %s" % sorted(skipped_unknown)) if skipped_unknown else ""))
    before = len(blocks(tgt, "segment")) + len(blocks(tgt, "via"))
    print("target blocks before: %d (segments %d, vias %d)"
          % (before, len(blocks(tgt, "segment")), len(blocks(tgt, "via"))))
    if dry:
        return 0

    # splice before the final closing paren of the file
    cut = tgt.rstrip().rfind(")")
    if cut < 0:
        print("target is not a closed s-expression")
        return 1
    new = tgt[:cut] + "\n" + "\n".join(picked) + "\n" + tgt[cut:]
    # paren balance check before writing anything
    depth = 0
    inq = False
    for i, c in enumerate(new):
        if inq:
            if c == "\\":
                continue
            if c == '"':
                inq = False
            continue
        if c == '"':
            inq = True
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth < 0:
                print("paren depth went negative at byte %d" % i)
                return 1
    if depth != 0:
        print("paren depth %d after splice -- refusing to write" % depth)
        return 1

    open(target_path, "w", encoding="utf-8", newline="\n").write(new)
    check = open(target_path, encoding="utf-8").read()
    after = len(blocks(check, "segment")) + len(blocks(check, "via"))
    print("wrote %s: %d blocks after (%+d)" % (os.path.basename(target_path),
                                               after, after - before))
    if after != before + len(picked):
        print("COUNT MISMATCH -- merge may be incomplete")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))