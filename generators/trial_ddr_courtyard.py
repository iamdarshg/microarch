"""Compare legal quarter-turns for the right-hand DRAM without changing the review board."""
from pathlib import Path
import sys, math
import pcbnew as k
src,dst=map(Path,sys.argv[1:]);assert not dst.exists() and src!=dst
b=k.LoadBoard(str(src)); assert not list(b.GetTracks()) and b.GetCopperLayerCount()==8
fs={f.GetReference():f for f in b.GetFootprints()};u=fs['U202'];soc=fs['U1'];layer=u.GetLayer();assert layer==k.F_Cu

def box(f):
 p=f.GetCourtyard(layer);return p.BBox() if p.OutlineCount() else f.GetBoundingBox(False,False)

def count(f):
 g=box(f);return sorted(r for r,v in fs.items() if v!=f and v.GetLayer()==layer and g.Intersects(box(v)))

def dq(f):return {p.GetNetname():p.GetPosition() for p in f.Pads() if '/DDR3_DQ' in p.GetNetname()}
s=dq(soc);edge=b.GetBoardEdgesBoundingBox(); old=u.GetPosition();ori=u.GetOrientationDegrees(); before=count(u);print('initial neighbours',before);assert 'U1' in before
choices=[]
for a in (0,180):
 u.SetOrientationDegrees(a)
 for x in (33,33.5,34,34.5,35):
  for y in (32,32.5,33,33.5,34,34.5):
   u.SetPosition(k.VECTOR2I(k.FromMM(x),k.FromMM(y)));g=box(u); margin=min(g.GetLeft()-edge.GetLeft(),edge.GetRight()-g.GetRight(),g.GetTop()-edge.GetTop(),edge.GetBottom()-g.GetBottom())/1e6
   if margin<0.5 or g.GetLeft()-box(soc).GetRight()<300000:continue
   others=count(u);d=dq(u);v=sum(math.dist(tuple(p),tuple(s[n]))/1e6 for n,p in d.items() if n in s);choices.append((len(others),v,a,x,y,others))
assert choices
n,length,a,x,y,others=min(choices);u.SetOrientationDegrees(a);u.SetPosition(k.VECTOR2I(k.FromMM(x),k.FromMM(y)));print('chosen',a,x,y,'remaining neighbours',others,'SoC gap mm',(box(u).GetLeft()-box(soc).GetRight())/1e6);k.SaveBoard(str(dst),b)
c=k.LoadBoard(str(dst));f=next(p for p in c.GetFootprints() if p.GetReference()=='U202');assert f.GetPosition()==u.GetPosition() and f.GetOrientationDegrees()==a and not box(f).Intersects(box(soc));print('persisted')
