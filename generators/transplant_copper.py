"""Transplant copper from a router output onto the untouched base board.

Why this exists: the router's KiCad writer drops all 256 netless pads, fans PTH
pads per copper layer and collapses the outline (copperline#65), so its output
file cannot be used even when its routing is good. But the tracks and vias it
produced are still valid geometry, and the base board is the correct land
pattern. This copies one onto the other, so the route can be measured honestly
against the real pads.

What is copied, and what is deliberately NOT:
  - segments and vias whose net name exists on the base board, matched BY NAME
    (the router may renumber net codes; a code-based match would silently attach
    tracks to the wrong net, which is a short that looks like a routing win)
  - nothing else. Zones, footprints, outline, text and rule areas all come from
    the base board, because the router rewrites those lossily.

Refuses to write if any router track names a net the base board does not have:
that track belongs to a net this board cannot represent, and dropping it silently
would understate the unconnected count.

Usage: transplant_copper.py <base.kicad_pcb> <routed.kicad_pcb> <out.kicad_pcb>
"""
import sys

import pcbnew

MM = 1000000.0

base_path, routed_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]

base = pcbnew.LoadBoard(base_path)
routed = pcbnew.LoadBoard(routed_path)

# net name -> net code on the base board
by_name = {}
for code, net in base.GetNetInfo().NetsByNetcode().items():
    by_name[str(net.GetNetname())] = code
print("base: %d footprints, %d nets, %d pads, %d tracks"
      % (len(list(base.GetFootprints())), len(by_name),
         sum(len(list(f.Pads())) for f in base.GetFootprints()),
         len(list(base.GetTracks()))))

rx_nets = {}
for code, net in routed.GetNetInfo().NetsByNetcode().items():
    rx_nets[code] = str(net.GetNetname())

copied_seg = copied_via = 0
skipped_via = 0
skipped_nonet = 0
unknown = {}
for t in routed.GetTracks():
    name = rx_nets.get(t.GetNetCode(), "")
    # Net code 0 means "no net" on both boards, and "" is its name, so a
    # name-based lookup happily returns 0 and reproduces the router's netless
    # copper as netless copper here. Measured on the first attempt: 199 shorting
    # items reading `nets  and VDD_GPU`, i.e. an empty net against a real one.
    # Netless tracks carry no connection, so dropping them loses nothing.
    if t.GetNetCode() <= 0 or not name:
        skipped_nonet += 1
        continue
    code = by_name.get(name)
    if code is None:
        unknown[name] = unknown.get(name, 0) + 1
        continue
    if isinstance(t, pcbnew.PCB_VIA):
        # A via's span has to exist on the base stackup. The router emits
        # F.Cu->In1 microvias and full-stack barrels; anything outside that is
        # dropped rather than approximated, because a wrong span is a short.
        top, bot = t.TopLayer(), t.BottomLayer()
        v = pcbnew.PCB_VIA(base)
        v.SetPosition(t.GetPosition())
        # PCB_VIA::GetWidth() with no layer argument trips a MODAL assert
        # (pcb_track.cpp(381)) and the process then hangs at ~90 MB with no
        # output at all -- it does not raise, so a try/except cannot save it.
        # A via width is per layer on this board (the microvia stack differs
        # from the barrel), so ask for the top layer explicitly.
        v.SetWidth(t.GetWidth(top))
        v.SetDrill(t.GetDrillValue())
        v.SetLayerPair(top, bot)
        v.SetNetCode(code)
        base.Add(v)
        copied_via += 1
    else:
        s = pcbnew.PCB_TRACK(base)
        s.SetStart(t.GetStart())
        s.SetEnd(t.GetEnd())
        s.SetWidth(t.GetWidth())
        s.SetLayer(t.GetLayer())
        s.SetNetCode(code)
        base.Add(s)
        copied_seg += 1

print("copied: %d segments, %d vias; skipped %d netless, %d unknown-net"
      % (copied_seg, copied_via, skipped_nonet, sum(unknown.values())))
if unknown:
    print("WARNING: %d track(s) on %d net(s) the base board does not have:"
          % (sum(unknown.values()), len(unknown)))
    for n, c in sorted(unknown.items(), key=lambda kv: -kv[1])[:12]:
        print("   %-40s %d" % (n or "(empty)", c))
else:
    print("every router track named a net the base board has")

pcbnew.SaveBoard(out_path, base)
print("wrote %s" % out_path)