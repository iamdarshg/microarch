"""Conservative same-side fit screen; not DRC or enclosure validation."""
import argparse
import hashlib
from pathlib import Path

import pcbnew as p

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("board", type=Path)
board = parser.parse_args().board
# Historical pre-DNP geometry from main 6ceeccc7; use git cat-file as documented.
sha = "b6dab7b3e80a7a553c9867d3c8d8f668118e20d45e4815796893b3e40bc64212"
contents = board.read_bytes().replace(b"\r\n", b"\n")
if hashlib.sha256(contents).hexdigest() != sha:
    parser.error("expected exact Microarch run7 KiCad board")
b=p.LoadBoard(str(board))
mm=lambda q:p.ToMM(q)
def xy(pnt):return mm(pnt.x),mm(pnt.y)
def box(q):return tuple(mm(i) for i in (q.GetX(),q.GetY(),q.GetRight(),q.GetBottom()))
bb=box(b.GetBoardEdgesBoundingBox());print("edge bounds",bb)
fpts={f.GetReference():f for f in b.GetFootprints()}
def obstacle(f):
    cs=[box(d.GetBoundingBox()) for d in f.GraphicalItems() if p.ToMM(d.GetBoundingBox().GetWidth()) != 0 and d.GetLayerName().endswith("CrtYd")]
    cs.extend(box(pad.GetBoundingBox()) for pad in f.Pads())
    if not cs:return box(f.GetBoundingBox(False, False))
    return min(a[0] for a in cs),min(a[1] for a in cs),max(a[2] for a in cs),max(a[3] for a in cs)
def touching(a,b):
    return min(a[2],b[2])>max(a[0],b[0]) and min(a[3],b[3])>max(a[1],b[1])
def rect(x,y,ang,margin=.25):
    # Max of vendor copper and body per axis: land span 6.756 mm,
    # body length 5.49 +/- 0.254 mm, width 5.18 +/- 0.254 mm.
    hx,hy=((3.378,2.717) if ang%180==0 else (2.717,3.378))
    return x-hx-margin,y-hy-margin,x+hx+margin,y+hy+margin
obs=[(f.GetReference(),f.GetLayerName(),obstacle(f)) for f in fpts.values() if f.GetReference()!="L401"]
def coll(x,y,a,side):
    r=rect(x,y,a)
    return sorted(n for n,s,c in obs if s==side and touching(r,c))
x,y=xy(fpts['L401'].GetPosition())
for a in (0,90):
    r=rect(x,y,a,0)
    print("As-is",a,r,"top-edge clearance",round(r[1]-bb[1],3),
          "obstacles with courtyard",coll(x,y,a,'F.Cu'))
x,y=xy(fpts['U402'].GetPosition())
print("U402 neighborhood search, 0.2mm grid within 8mm; same-side mechanical only")
for s in ('F.Cu','B.Cu'):
    hits=[]
    for i in range(-40,41):
        for j in range(-40,41):
            xx,yy=x+i*.2,y+j*.2
            if i*i+j*j>1600:continue
            for a in (0,90):
                rr=rect(xx,yy,a)
                if rr[0]<bb[0] or rr[1]<bb[1] or rr[2]>bb[2] or rr[3]>bb[3]:continue
                if not coll(xx,yy,a,s):hits.append((i*i+j*j,round(xx,2),round(yy,2),a))
    print(s,len(hits),sorted(hits)[:5])
