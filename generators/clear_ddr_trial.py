"""Local nearest-clear relocation on the unrouted DDR trial only. No edits to source."""
import pcbnew as k
from pathlib import Path
import sys,math
src,dst=map(Path,sys.argv[1:]); assert src!=dst and not dst.exists(); b=k.LoadBoard(str(src)); assert not list(b.GetTracks()); fs={f.GetReference():f for f in b.GetFootprints()}; top=k.F_Cu

def rect(bb):return tuple(v/1e6 for v in (bb.GetLeft(),bb.GetTop(),bb.GetRight(),bb.GetBottom()))
def box(f):
 c=f.GetCourtyard(f.GetLayer());return rect(c.BBox() if c.OutlineCount() else f.GetBoundingBox(False,False))
def hit(a,d,m=0.10):return a[0]<d[2]+m and a[2]>d[0]-m and a[1]<d[3]+m and a[3]>d[1]-m
boxes={r:box(f) for r,f in fs.items() if f.GetLayer()==top};fixed=[rect(p.GetBoundingBox()) for f in fs.values() if f.GetLayer()!=top for p in f.Pads() if p.GetDrillSize().x];victims=[r for r,v in boxes.items() if r!='U202' and hit(v,boxes['U202'])];assert victims and all(r.startswith(('C','R')) for r in victims);edge=rect(b.GetBoardEdgesBoundingBox()); offsets=sorted(((x*.25,y*.25) for x in range(-76,77) for y in range(-76,77)),key=lambda q:math.hypot(*q));
for r in sorted(victims,key=lambda r:-((boxes[r][2]-boxes[r][0])*(boxes[r][3]-boxes[r][1]))):
 bb=boxes.pop(r);obs=[*boxes.values(),*fixed];f=fs[r];pos=f.GetPosition()
 for x,y in offsets:
  t=(bb[0]+x,bb[1]+y,bb[2]+x,bb[3]+y)
  if t[0]<edge[0]+.5 or t[1]<edge[1]+.5 or t[2]>edge[2]-.5 or t[3]>edge[3]-.5 or any(hit(t,v) for v in obs):continue
  f.SetPosition(k.VECTOR2I(pos.x+k.FromMM(x),pos.y+k.FromMM(y)));boxes[r]=box(f);break
 else:
  # Keep unresolved components visible and netlisted, outside the board, for manual placement.
  right=max(v[2] for v in boxes.values()); x=right+2-bb[0]; f.SetPosition(k.VECTOR2I(pos.x+k.FromMM(x),pos.y));boxes[r]=box(f);print('Parked for hand placement:',r)
k.SaveBoard(str(dst),b);check=k.LoadBoard(str(dst));g={f.GetReference():box(f) for f in check.GetFootprints() if f.GetLayer()==top};assert all(not hit(g[r],bb) for r in [*victims,'U202'] for s,bb in g.items() if r!=s);print('Saved and rechecked',len(victims),'relocations:',','.join(sorted(victims)))
