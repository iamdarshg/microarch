"""Where did the router put its copper? Layer census of tracks and vias."""
import sys, collections
import pcbnew

p = sys.argv[1]
b = pcbnew.LoadBoard(p)
tracks = list(b.GetTracks())
seg = [t for t in tracks if t.Type() == pcbnew.PCB_TRACE_T]
vias = [t for t in tracks if t.Type() == pcbnew.PCB_VIA_T]

per = collections.Counter()
for t in seg:
    per[b.GetLayerName(t.GetLayer())] += 1
print("segments per layer:")
for k, v in sorted(per.items(), key=lambda kv: -kv[1]):
    print("   %-8s %d" % (k, v))

# how long are they
tot = sum(t.GetLength() / 1e6 for t in seg)
print("total track length %.1f mm" % tot)

# nets touched
nets = collections.Counter()
for t in seg:
    nets[t.GetNetname()] += 1
print("nets with any segment:", len(nets))
print("top nets:", nets.most_common(8))

# does a track on a plane layer exist?
plane_layers = {"In2.Cu", "In5.Cu"}
bad = [t for t in seg if b.GetLayerName(t.GetLayer()) in plane_layers]
print("segments on plane layers:", len(bad))
if bad:
    print("   sample nets:", collections.Counter(t.GetNetname() for t in bad).most_common(6))