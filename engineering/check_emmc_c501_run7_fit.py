"""Static C501 placement screening only. Does not move or write a PCB."""
import argparse
import hashlib
import math
from pathlib import Path

import pcbnew as p

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument('board', type=Path)
path = ap.parse_args().board
blob = hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
if blob != '21a06b7865d718e7d61f4b190b5c76eecd9c6063c4e50922e1660cfe9f53cbd8':
    ap.error('Expected exact current Microarch run7 board with #4 DNP metadata.')
b = p.LoadBoard(str(path))
mm = p.ToMM
def xy(a): return mm(a.x), mm(a.y)
def box(a): return tuple(mm(v) for v in (a.GetX(), a.GetY(), a.GetRight(), a.GetBottom()))
def union(parts): return tuple((min if i<2 else max)(a[i] for a in parts) for i in range(4))
def around(x,y,hx,hy): return (x-hx,y-hy,x+hx,y+hy)
def overlap(a,b): return min(a[2],b[2])>max(a[0],b[0]) and min(a[3],b[3])>max(a[1],b[1])
def inside(a,b): return all((a[i]>=b[i] if i<2 else a[i]<=b[i]) for i in range(4))
fs={f.GetReference():f for f in b.GetFootprints()}
c=fs['C501']; u=fs['U501']
pp={a.GetNumber():a for a in c.Pads()}
pin={a.GetNumber():a for a in u.Pads()}['C2']
net=pin.GetNetname()
assert net==pp['1'].GetNetname() and pp['2'].GetNetname()=='GND'
x0,y0=xy(c.GetPosition())
xpin,ypin=xy(pin.GetPosition())
base=math.dist(xy(pp['1'].GetPosition()),(xpin,ypin))
outline=box(b.GetBoardEdgesBoundingBox())
courtyard=union([box(d.GetBoundingBox()) for d in c.GraphicalItems() if d.GetLayerName().endswith(('CrtYd','Courtyard'))])
hx=max(x0-courtyard[0],courtyard[2]-x0); hy=max(y0-courtyard[1],courtyard[3]-y0)
print('Base ball to C501.1 projected distance (mm):',round(base,3))
print('C501 courtyard half dimensions (mm):',round(hx,3),round(hy,3))
print('Pins:',u.GetLayerName(),(xpin,ypin),c.GetLayerName(),xy(pp['1'].GetPosition()))
for layer in (p.F_Cu,p.B_Cu):
    s=b.GetLayerName(layer)
    # Front/back courtyard objects and all plated/NPTH pad or via exclusion.
    obstacles=[]
    named=[]
    foreign=[]
    via_obstacles=[]
    for ref,f in fs.items():
        if ref=='C501':continue
        if f.GetLayer()==layer:
            shapes=[box(d.GetBoundingBox()) for d in f.GraphicalItems() if d.GetLayerName().endswith(('CrtYd','Courtyard'))]
            pads=[box(a.GetBoundingBox()) for a in f.Pads() if a.IsOnLayer(layer)]
            footprint_box=union(shapes+pads or [box(f.GetBoundingBox(False,False))])
            obstacles.append(footprint_box)
            named.append((ref,footprint_box))
        for pad in f.Pads():
            if pad.GetAttribute() in (p.PAD_ATTRIB_PTH,p.PAD_ATTRIB_NPTH):
                obstacles.append(box(pad.GetBoundingBox()))
    for t in b.GetTracks():
        if isinstance(t,p.PCB_VIA):
            via_obstacles.append(box(t.GetBoundingBox()))
        elif t.GetLayer()==layer and t.GetNetname() not in (net,'GND'):
            g=box(t.GetBoundingBox())
            if g[0]<xpin+8 and g[2]>xpin-8 and g[1]<ypin+8 and g[3]>ypin-8:
                foreign.append(g)
    obstacles=[g for g in obstacles if g[0]<xpin+8 and g[2]>xpin-8 and g[1]<ypin+8 and g[3]>ypin-8]
    geometric=[]; pad_clear=[]; before_vias=[]; compact=[]; footprint_free=0
    for i in range(-30,31):
      for j in range(-30,31):
        if i*i+j*j>900: continue
        x,y=xpin+i*.2,ypin+j*.2
        for d,(dx,dy) in enumerate(((-.775,0),(0,.775),(.775,0),(0,-.775))):
          wx,wy=(hx,hy) if d%2==0 else (hy,hx)
          r=around(x,y,wx+.20,wy+.20)
          if not inside(r,outline): continue
          footprint_free+=1
          s1,s2=(x+dx,y+dy),(x-dx,y-dy)
          cand=(round(math.dist(s1,(xpin,ypin)),3),round(x,3),round(y,3),d*90,tuple(round(n,3) for n in s1))
          hits=tuple(sorted(ref for ref,g in named if overlap(r,g)))
          if cand[0] <= 3.5:compact.append((len(hits),cand,hits))
          if any(overlap(r,g) for g in obstacles): continue
          before_vias.append(cand)
          if any(overlap(r,g) for g in via_obstacles):continue
          geometric.append(cand)
          w,h=(.45,.475) if d%2==0 else (.475,.45)
          if not any(overlap(around(*v,w+.20,h+.20),g) for v in (s1,s2) for g in foreign):
              pad_clear.append(cand)
    print(s,'edge-only positive control',footprint_free,'compact obstruction examples',sorted(compact)[:1])
    print(s,'ignoring vias: placement-only candidates',len(before_vias),'closest',sorted(before_vias)[:1])
    print(s,'retaining vias: mechanical candidates',len(geometric),'projected nearest',sorted(geometric)[:1])
    print(s,'after foreign-track envelope screen',len(pad_clear),'shortest',sorted(pad_clear)[:1])
