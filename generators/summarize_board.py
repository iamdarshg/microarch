"""Summarise a routed board: what the router actually put back."""
import sys, collections
import pcbnew

p = sys.argv[1]
b = pcbnew.LoadBoard(p)
fps = list(b.GetFootprints())
tracks = list(b.GetTracks())
seg = [t for t in tracks if t.Type() == pcbnew.PCB_TRACE_T]
vias = [t for t in tracks if t.Type() == pcbnew.PCB_VIA_T]
kinds = collections.Counter({"micro": 0, "blind": 0, "thru": 0})
for v in vias:
    # THREE buckets, not two. The old test was "microvia or else thru", which
    # silently reported the 40 blind/buried HDI barrels as through vias -- and
    # a through via is a different fabrication step and a different cost, so
    # that mislabelling overstated the drill cost of the board.
    t = v.GetViaType()
    if t == pcbnew.VIATYPE_MICROVIA:
        kinds["micro"] += 1
    elif t == pcbnew.VIATYPE_THROUGH:
        kinds["thru"] += 1
    else:
        kinds["blind"] += 1
spans = collections.Counter()
for v in vias:
    # PCB_VIA has SetLayerPair but no getter in this pcbnew build; the
    # layer set is the reliable read.
    ls = [b.GetLayerName(l) for l in v.GetLayerSet().Seq()]
    spans[ls[0] + " -> " + ls[-1]] += 1
print("file", p)
print("footprints", len(fps))
print("pads", sum(len(list(f.Pads())) for f in fps))
print("tracks", len(tracks), "segments", len(seg), "vias", len(vias), dict(kinds))
print("via spans", dict(spans))
print("nets", b.GetNetCount())
print("zones", len(list(b.Zones())))
bb = b.GetBoardEdgesBoundingBox()
print("outline %.2f x %.2f mm" % (bb.GetWidth() / 1e6, bb.GetHeight() / 1e6))
un = b.GetConnectivity().GetUnconnectedCount(False)
print("unconnected (ratsnest)", un)
# how many pads have a net at all
nopad = [f.GetReference() for f in fps if not list(f.Pads())]
if nopad:
    print("footprints with no pads:", nopad[:10])