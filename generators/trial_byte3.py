"""One bounded DDR byte-lane escape experiment on the unrouted placement copy.
Connectivity trial only, not a length/impedance or differential-pair signoff.
Grid 0.1 mm; exact ball centres retained at endpoints. No via stacks.
"""
import sys,math,re,heapq
from pathlib import Path
import pcbnew as k
src,dst=map(Path,sys.argv[1:3]);assert src!=dst and not dst.exists(); b=k.LoadBoard(str(src));fixed=list(b.GetTracks()); front='--front' in sys.argv[3:]; assert not fixed or (front and len({t.GetNetCode() for t in fixed})==7) or (len(fixed)==10 and {t.GetNetname().split('/')[-1] for t in fixed}=={'DDR3_DQS3P','DDR3_DQS3N'});fs={f.GetReference():f for f in b.GetFootprints()}; suffix=lambda p:p.GetNetname().split('/')[-1]; names=['DDR3_DQS3P','DDR3_DQS3N']+['DDR3_DQ%d'%i for i in range(24,32)]+['DDR3_DM3'];refmaps=[{suffix(p):p for p in fs[r].Pads()} for r in ('U1','U202')]; E={n:[m[n] for m in refmaps] for n in names};assert all(a.GetNetCode()==z.GetNetCode()>0 for a,z in E.values()); b.BuildConnectivity();before=b.GetConnectivity().GetUnconnectedCount(False)
scale=100000; xy=lambda p:(p.x/scale,p.y/scale);grid=lambda q:tuple(round(v) for v in q); pins={n:[xy(p.GetPosition()) for p in ends] for n,ends in E.items()};ban=set(); dirs=[(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]
def disk(s,q,r):
 for i in range(math.floor(q[0]-r),math.ceil(q[0]+r)+1):
  for j in range(math.floor(q[1]-r),math.ceil(q[1]+r)+1):
   if math.hypot(i-q[0],j-q[1])<=r:s.add((i,j))
frontpads={}
for f in fs.values():
 for p in f.Pads():
  if front and p.IsOnLayer(k.F_Cu):
   bb=p.GetBoundingBox(); x,y=xy(bb.GetOrigin()); w,h=xy(bb.GetSize()); region=frontpads.setdefault(suffix(p),set())
   if p.GetShape()==k.PAD_SHAPE_CIRCLE:disk(region,xy(p.GetPosition()),w/2+1.65)
   else:region.update((i,j) for i in range(math.ceil(x-1.65),math.floor(x+w+1.65)+1) for j in range(math.ceil(y-1.65),math.floor(y+h+1.65)+1))
  elif not front and (p.IsOnLayer(k.In1_Cu) or p.GetDrillSize().x):
   bb=p.GetBoundingBox(); x,y=xy(bb.GetOrigin()); w,h=xy(bb.GetSize());ban.update((i,j) for i in range(math.floor(x-2),math.ceil(x+w+2)+1) for j in range(math.floor(y-2),math.ceil(y+h+2)+1))
if fixed:
 for tr in fixed:
  if front and not tr.IsOnLayer(k.F_Cu):continue
  a,z=xy(tr.GetStart()),xy(tr.GetEnd()); steps=max(1,math.ceil(math.dist(a,z)*4)); radius=3.0 if isinstance(tr,k.PCB_VIA) else 2.65
  for j in range(steps+1):disk(ban,(a[0]+(z[0]-a[0])*j/steps,a[1]+(z[1]-a[1])*j/steps),radius)
 names=[n for n in names[2:] if n not in {suffix(t) for t in fixed}]
 if len(sys.argv)>3:
  import random
  random.Random(int(sys.argv[3])).shuffle(names)
made=[]
for n in names:
 s,t=pins[n]; start,goal=grid(s),grid(t); obs=ban.copy()
 if front:
  for m,reg in frontpads.items():
   if m!=n:obs.update(reg)
 for m,ps in pins.items():
  if m!=n:
   for q in ps:disk(obs,q,2.9)
 if start in obs or goal in obs:continue
 Q=[(0,0,start)];dist={start:0};prev={}; steps=0
 while Q and steps<38000:
  _,cost,v=heapq.heappop(Q)
  if cost!=dist[v]:continue
  steps+=1
  if v==goal:break
  for dx,dy in dirs:
   w=(v[0]+dx,v[1]+dy)
   if not(90<=w[0]<=410 and 200<=w[1]<=412) or w in obs or (dx and dy and ((w[0],v[1]) in obs or (v[0],w[1]) in obs)):continue
   d=cost+(14 if dx and dy else 10)
   if d<dist.get(w,10**9):dist[w]=d;prev[w]=v;ax,ay=abs(w[0]-goal[0]),abs(w[1]-goal[1]);heapq.heappush(Q,(d+10*max(ax,ay)+4*min(ax,ay),d,w))
 else:continue
 path=[goal];
 while path[-1]!=start:path.append(prev[path[-1]])
 path.reverse(); pts=[s,start];direction=None
 for a,z in zip(path,path[1:]):
  d=(z[0]-a[0],z[1]-a[1]);
  if d!=direction:pts.append(a);direction=d
 pts.extend((goal,t));net=E[n][0].GetNetCode();vec=lambda q:k.VECTOR2I(*[round(v*scale) for v in q]);
 for q in (() if front else (s,t)):
  v=k.PCB_VIA(b);v.SetViaType(k.VIATYPE_MICROVIA);v.SetLayerPair(k.F_Cu,k.In1_Cu);v.SetPosition(vec(q));v.SetWidth(200000);v.SetDrill(100000);v.SetNetCode(net);b.Add(v);disk(ban,q,2.9)
 for a,z in zip(pts,pts[1:]):
  if vec(a)==vec(z):continue
  tr=k.PCB_TRACK(b);tr.SetStart(vec(a));tr.SetEnd(vec(z));tr.SetLayer(k.F_Cu if front else k.In1_Cu);tr.SetWidth(100000);tr.SetNetCode(net);b.Add(tr)
 for q in path:disk(ban,q,2.6)
 made.append(n)
print("Added:",made,"missing:",sorted(set(names)-set(made)),flush=True);assert made;k.SaveBoard(str(dst),b);c=k.LoadBoard(str(dst));c.BuildConnectivity();after=c.GetConnectivity().GetUnconnectedCount(False);print('connected',made,'missing',sorted(set(names)-set(made)),before,after);assert before-after==len(made)
