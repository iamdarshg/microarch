"""Bounded, one-net DDR escape experiment. Never edit the input review board."""
from pathlib import Path
import sys, math
import pcbnew as k
src,dst=map(Path,sys.argv[1:3]); assert src.resolve()!=dst.resolve() and not dst.exists()
b=k.LoadBoard(str(src)); assert b.GetCopperLayerCount()==8 and not list(b.GetTracks())
fs={f.GetReference():f for f in b.GetFootprints()}; ends=[next(p for p in fs[r].Pads() if p.GetNumber()==n) for r,n in [('U1','A25'),('U202','C2')]]
net=ends[0].GetNetCode(); assert net>0 and ends[1].GetNetCode()==net and ends[0].GetNetname().endswith('/DDR3_DQ27')
b.BuildConnectivity(); before=b.GetConnectivity().GetUnconnectedCount(False)
a,z=[p.GetPosition() for p in ends]; dx=z.x-a.x; dy=z.y-a.y; length=min(abs(dx),abs(dy)); corner=k.VECTOR2I(a.x+int(math.copysign(length,dx)),a.y+int(math.copysign(length,dy)))
for pos in (a,z):
 v=k.PCB_VIA(b); v.SetViaType(k.VIATYPE_MICROVIA); v.SetLayerPair(k.F_Cu,k.In1_Cu);v.SetPosition(pos);v.SetWidth(200000);v.SetDrill(100000);v.SetNetCode(net);b.Add(v)
for i,j in ((a,corner),(corner,z)):
 if i==j:continue
 t=k.PCB_TRACK(b);t.SetStart(i);t.SetEnd(j);t.SetLayer(k.In1_Cu);t.SetWidth(100000);t.SetNetCode(net);b.Add(t)
k.SaveBoard(str(dst),b); c=k.LoadBoard(str(dst));c.BuildConnectivity();after=c.GetConnectivity().GetUnconnectedCount(False);print(f'{before=} {after=} copper_objects={len(list(c.GetTracks()))}');assert after==before-1
