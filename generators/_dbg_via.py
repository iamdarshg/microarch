"""Diagnose the via objects already on the board (type, span, size, DRC limits)."""
import pcbnew

b = pcbnew.LoadBoard(r"D:\codeporjects\small-board\kicad\small-board\small-board.kicad_pcb")
vs = [t for t in b.GetTracks() if isinstance(t, pcbnew.PCB_VIA)]
print("vias:", len(vs))
v = vs[0]
print("GetViaType:", v.GetViaType(), " VIATYPE_MICROVIA:", pcbnew.VIATYPE_MICROVIA,
      " VIATYPE_THROUGH:", pcbnew.VIATYPE_THROUGH)
print("TopLayer:", b.GetLayerName(v.TopLayer()),
      " BottomLayer:", b.GetLayerName(v.BottomLayer()))
print("width_mm:", v.GetWidth() / 1e6, " drill_mm:", v.GetDrill() / 1e6)
ds = b.GetDesignSettings()
for a in ("m_MicroViasAllowed", "m_MicroViasMinDrill", "m_MicroViasMinSize",
          "m_ViasMinSize", "m_ViasMinDrill", "m_MinThroughDrill"):
    print(a, "=", getattr(ds, a, "n/a"))
print("net class of that via:", v.GetNetname())