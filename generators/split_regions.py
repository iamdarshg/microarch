"""Split the board into routing regions, one self-contained kicad_pcb each.

WHY A REGION IS A DIFFERENT PROBLEM, measured. The whole-board routing problem
does not converge: both routers spend 1000+ s and time out or exit on a
violation. Copperline's report says why -- `nets_routed 1`, `tasks_routed 0`,
`hierarchy_fallback_tasks 29`, `pads_infeasible 335` -- 275 nets and 1451
terminals in one search, with the 0.5 mm ball field as the wall.

A region is small: the PMIC cluster is one QFN, five inductors, their caps and
~40 nets inside 20 mm. That is a search a router can finish.

WHY THE MERGE IS EXACT. A net belongs to exactly one region -- the one holding
most of its pads. Two regions therefore never both lay copper on the same net, so
merging is "copy every track whose net is owned by this region", keyed by net
name. No arbitration needed, and no geometric negotiation.

WHAT EACH REGION FILE CONTAINS, and why it is built by deletion:
  * every footprint that owns a pad on one of the region's nets. That includes
    the SoC for the nets that reach it, so a region is never asked to reach a pin
    it cannot see.
  * every track already routed on a region net, so a router does not redo work
    and the merge is idempotent.
  * nothing else. Deleting the rest is what makes the problem small.
Footprints are deleted by reference; `board.Remove()` is safe here because this
process deletes, exports and exits without reusing the board object (the SWIG
corruption documented in reports/routing-status.md only bites on reuse).

OUTPUT:
  work/regions/<name>.kicad_pcb   the region problem
  work/regions/<name>.json        manifest: nets, refs, pad count, bbox, size
  work/regions/regions.json       all manifests, plus the net->region map
"""
import json
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MM = 1000000.0
# A region is cut from an ACCUMULATING board, not from the bare design. Regions
# are routed one at a time and each must see the copper the previous ones laid,
# or their tracks cross: merging four independently routed regions produced 200
# `shorting_items` in this design, including `HALOW_VBAT` crossing a `WIFI_LPO`
# via at (12.97, 30.53) and `WIFI_VSEL` crossing the USB-C shell pad of J401.
# Setting REGION_BASE to a board that already holds earlier regions' copper makes
# that copper a real obstacle (it is ordinary routed track in the region file, and
# `split_regions.py` keeps tracks on kept nets only), so the conflict is prevented
# instead of being pruned away afterwards.
BOARD = os.environ.get("REGION_BASE") or os.path.join(
    ROOT, "kicad", "small-board", "small-board.kicad_pcb")
OUT = os.path.join(ROOT, "work", "regions")

# region -> reference designators. Physical clusters, not schematic sheets: a
# region has to be a place on the copper, so it is defined by parts that sit
# next to each other. Ranges are written out because a prefix match would put
# C101 (SoC decoupling) in the SoC region and C1101 (audio) in audio, which is
# right, but also put C201 (DDR VREF) in a "C2" bucket -- explicit is safer.
REGIONS = {
    "ddr": ["U201", "U202", "U203"]
           + ["R2%02d" % i for i in range(1, 40)]
           + ["C2%02d" % i for i in range(1, 40)],
    "pmic": ["U301", "Y301"]
            + ["L3%02d" % i for i in range(1, 6)]
            + ["R3%02d" % i for i in range(1, 20)]
            + ["C3%02d" % i for i in range(1, 40)],
    "powerin": ["J401", "U401", "U402", "U403", "U404", "J402", "SW401"]
               + ["L4%02d" % i for i in range(1, 6)]
               + ["R4%02d" % i for i in range(1, 30)]
               + ["C4%02d" % i for i in range(1, 30)],
    "storage": ["U501"] + ["R5%02d" % i for i in range(1, 12)]
               + ["C5%02d" % i for i in range(1, 12)],
    "wifi": ["U601", "Y601", "J601", "L601"]
            + ["R6%02d" % i for i in range(1, 20)]
            + ["C6%02d" % i for i in range(1, 20)],
    "halow": ["U701", "Y701", "J701", "L701"]
             + ["R7%02d" % i for i in range(1, 30)]
             + ["C7%02d" % i for i in range(1, 20)],
    "display": ["J901"] + ["R9%02d" % i for i in range(1, 12)]
               + ["C9%02d" % i for i in range(1, 12)],
    "camera": ["J1001"] + ["R10%02d" % i for i in range(1, 12)]
              + ["C10%02d" % i for i in range(1, 12)],
    "audio": ["U1101", "U1102", "J1101", "J1102", "J1103"]
             + ["R11%02d" % i for i in range(1, 12)]
             + ["C11%02d" % i for i in range(1, 12)],
    "gpio": ["D101", "SW1201", "J1201", "TP1201", "TP1202"]
            + ["R1%02d" % i for i in range(1, 6)]
            + ["C12%02d" % i for i in range(1, 6)],
}

SOC = "U1"


def net_pads(board):
    out = {}
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        for p in fp.Pads():
            n = p.GetNetname()
            if n:
                out.setdefault(n, []).append((ref, p.GetNumber()))
    return out


def main(argv):
    only = argv[0] if argv else None
    board = pcbnew.LoadBoard(BOARD)
    npads = net_pads(board)

    owner = {}
    for net, pads in npads.items():
        # GND IS NEVER OWNED BY A REGION. It is poured on four layers and tied by
        # stitching vias, so there is nothing to route -- but "owning" it made the
        # ddr region (which holds most GND pads) keep the net, and a region that
        # owns GND asks the router to join 463 terminals: measured at 264 tasks,
        # every one `failed: net GND (timeout)`, 32/534 terminals in 423 s. With
        # GND fenced instead, the same region reached 198/223 terminals in 31
        # tasks. Keep it out of the ownership vote entirely.
        if net == "GND":
            owner[net] = None
            continue
        votes = {}
        for ref, _ in pads:
            for rname, refs in REGIONS.items():
                if ref in refs:
                    votes[rname] = votes.get(rname, 0) + 1
                    break
        owner[net] = (max(votes.items(), key=lambda kv: kv[1])[0]
                      if votes else None)

    ref_region = {}
    for rname, refs in REGIONS.items():
        for r in refs:
            ref_region[r] = rname

    os.makedirs(OUT, exist_ok=True)
    manifests = {}
    for rname, refs in REGIONS.items():
        if only and rname != only:
            continue
        nets = sorted(n for n, o in owner.items() if o == rname)
        if not nets:
            print("%-8s no nets -- skipped" % rname)
            continue
        keep_refs = set()
        for net in nets:
            for ref, _ in npads[net]:
                keep_refs.add(ref)

        b = pcbnew.LoadBoard(BOARD)
        keep = set(nets)
        # GND handling. TWO MEASURED FAILURES bracket the choice:
        #   * GND stripped to no-net: gpio completes cleanly (8/8 nets, 33/33
        #     tasks, 0 unconnected, 18 s, 98 MB) but the router cannot see the
        #     463 GND pads, so its copper crosses them and every merge attempt
        #     showed 199-201 `shorting_items`.
        #   * GND kept with its net: the router treats it as a net to route --
        #     gpio went 33 -> 264 tasks, every one "failed: net GND (timeout)",
        #     32/534 terminals in 423 s.
        #   * GND as a plane-backed net: also 264 tasks, same timeouts (the plane
        #     only removes pad-to-pad routing, not the 463 plane-access tasks).
        # So the region is routed WITHOUT GND (fast, complete) and the merge
        # applies a geometric GND-avoidance filter instead -- see
        # merge_regions.py's `avoids_gnd`. Set REGION_GND=keep to restore pads.
        if os.environ.get("REGION_GND") == "keep":
            for fp in b.GetFootprints():
                for p in fp.Pads():
                    if p.GetNetname() == "GND":
                        keep_refs.add(fp.GetReference())
                        keep.add("GND")
                        break
        # COLLECT FIRST, DELETE SECOND. `board.Remove()` corrupts this pcbnew
        # build's SWIG wrapper for objects fetched afterwards -- calling
        # `list(b.GetFootprints())` once tracks have been removed raises
        # `AttributeError: 'SwigPyObject' object has no attribute
        # 'GetReference'`. Measured here, not guessed: the first version deleted
        # tracks then listed footprints and died exactly there.
        # PRIOR REGIONS' COPPER BECOMES AN OBSTACLE, NOT DELETED.
        #
        # A track on a net this region does not own used to be dropped. That is why
        # four independently routed regions merged into 200 shorts: region N could
        # not see region N-1's copper at all. The fix uses the same idea as the GND
        # fence -- re-home the foreign track onto a private single-endpoint net, so
        # its geometry stays in the routing problem (clearance enforced, nothing
        # may cross it) while producing no routing task. The tracks are dropped from
        # the region's own report at merge time by net name, so they cannot be
        # added twice.
        foreign = [t for t in b.GetTracks() if t.GetNetname() not in keep
                   and t.GetNetname() and t.GetNetname() != "GND"]
        fenced_tracks = 0
        for i, t in enumerate(foreign):
            ni = pcbnew.NETINFO_ITEM(b, "XFENCE_%d" % (i + 1))
            b.Add(ni)
            t.SetNet(ni)
            fenced_tracks += 1
        keep_tracks = set()
        drop_tracks = [t for t in b.GetTracks()
                       if t.GetNetname() not in keep
                       and not t.GetNetname().startswith("XFENCE")]
        drop_fps = [fp for fp in b.GetFootprints()
                    if fp.GetReference() not in keep_refs]
        # Zones must go: copperline cannot import a filled pour ("copper zone
        # ignored with warning: degenerate polygon or over vertex cap (16384)"),
        # and a region is a routing problem, not a board. Measured on the gpio
        # region: In4.Cu and In6.Cu pours were both dropped by the importer.
        drop_zones = list(b.Zones())
        n_tracks, n_fps, n_zones = len(drop_tracks), len(drop_fps), len(drop_zones)
        for fp in drop_fps:
            b.Remove(fp)
        for t in drop_tracks:
            b.Remove(t)
        for z in drop_zones:
            b.Remove(z)

        # AND THE NETS THEMSELVES. Keeping a footprint keeps every net on it, so
        # the first version of this script produced a "gpio" region with 8 owned
        # nets but 209 nets in the file -- U1 alone drags in the whole netlist.
        # copperline then spent its budget on 209 nets and routed 0
        # (`nets_routed 0/209`). Clearing the net on every pad outside the
        # region's set is what actually makes the problem small.
        # GND PADS GET A PRIVATE FENCE NET EACH, AND SO DOES EVERY OTHER FOREIGN
        # PAD. Setting the net to code 0 is what the first version did, and it is
        # wrong for a reason that is easy to miss:
        # copperline's importer drops pads with `!has_net || net == 0`
        # (`src/kicad.cpp` L321), so a no-net pad is INVISIBLE, not an obstacle.
        #
        # Measured on the gpio region: 8 owned nets retained, 651 pads set to
        # no-net, and the merged result had 31 `shorting_items` -- the first one
        # `Pad AG9 [CSI_D0N] of U1` against `Via [MIPI_CSI_0V9]`, i.e. the router
        # put a via for one of its own rails straight onto a foreign SoC ball it
        # could not see.
        #
        # The three options, all measured:
        #   no-net (SetNetCode(0))  -> fastest region (gpio 8/8 in 18 s) but the
        #                              router cannot see the copper, so its tracks
        #                              cross 463 GND pads: 199-201 shorts per merge.
        #   keep net GND           -> the router treats 463 pads as terminals to
        #                              route: gpio tasks 33 -> 264, all "net GND
        #                              (timeout)", 32/534 terminals in 423 s.
        #   plane-backed GND       -> same 264 plane-access tasks, same timeouts.
        #   one pad per fence net  -> copper present (clearance enforced, nothing
        #                              may cross it) and no second terminal, so no
        #                              routing task at all.
        #
        # So EVERY non-owned copper pad is fenced, GND as `GFENCE_n` and the rest
        # as `PFENCE_n`. The names are prefixes the merge skips, because they exist
        # only inside a region file.
        cleared = 0
        fenced = 0
        fence_idx = 0
        pfence_idx = 0
        for fp in b.GetFootprints():
            for p in fp.Pads():
                nm = p.GetNetname()
                if not nm or nm in keep:
                    continue
                if nm == "GND":
                    if os.environ.get("REGION_GND", "fence") == "fence":
                        fence_idx += 1
                        name = "GFENCE_%d" % fence_idx
                    else:
                        p.SetNetCode(0)
                        cleared += 1
                        continue
                else:
                    pfence_idx += 1
                    name = "PFENCE_%d" % pfence_idx
                ni = pcbnew.NETINFO_ITEM(b, name)
                b.Add(ni)
                p.SetNet(ni)
                if nm == "GND":
                    fenced += 1
                else:
                    cleared += 0  # counted separately as foreign_pads_fenced

        path = os.path.join(OUT, rname + ".kicad_pcb")
        b.Save(path)
        xs, ys = [], []
        for fp in pcbnew.LoadBoard(path).GetFootprints():
            p = fp.GetPosition()
            xs.append(p.x / MM)
            ys.append(p.y / MM)
        man = {
            "region": rname,
            "file": os.path.basename(path),
            "nets": nets,
            "net_count": len(nets),
            "refs": sorted(keep_refs),
            "ref_count": len(keep_refs),
            "dropped": {"footprints": n_fps, "tracks": n_tracks,
                        "zones": n_zones, "pads_unassigned": cleared,
                        "pads_gnd_fenced": fenced,
                        "tracks_foreign_fenced": fenced_tracks},
            "bbox": [round(min(xs), 2), round(min(ys), 2),
                     round(max(xs), 2), round(max(ys), 2)] if xs else None,
            "size_mm": [round(max(xs) - min(xs), 1),
                        round(max(ys) - min(ys), 1)] if xs else None,
        }
        with open(os.path.join(OUT, rname + ".json"), "w", encoding="utf-8") as fh:
            json.dump(man, fh, indent=1)
        manifests[rname] = man
        print("%-8s %3d nets %3d refs  %-16s %s"
              % (rname, man["net_count"], man["ref_count"],
                 "x".join(str(v) for v in (man["size_mm"] or [])),
                 os.path.basename(path)))

    total = sum(m["net_count"] for m in manifests.values())
    print("regions %d, nets covered %d of %d"
          % (len(manifests), total, len(npads)))

    # nets whose pads are only on the SoC or on no owned part: nobody routes
    # them by region, so they are reported, not silently dropped.
    lost = sorted(n for n, o in owner.items() if o is None)
    print("unassigned nets: %d" % len(lost))
    with open(os.path.join(OUT, "regions.json"), "w", encoding="utf-8") as fh:
        json.dump({"regions": manifests, "unassigned": lost,
                   "owner": owner}, fh, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))