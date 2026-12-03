"""Place one symmetric, parallel DQS3 trunk on a fresh geometry trial, never production."""
import sys, math, cmath
from pathlib import Path
import pcbnew as k
src,dst=map(Path,sys.argv[1:]);assert src!=dst and not dst.exists()
b=k.LoadBoard(str(src));assert not list(b.GetTracks()) and b.GetCopperLayerCount()==8
fs={f.GetReference():f for f in b.GetFootprints()};ends={}
for pol in ('P','N'):
 ends[pol]=[next(p for p in fs[r].Pads() if p.GetNetname().endswith('/DDR3_DQS3'+pol)) for r in ('U1','U202')]
 assert ends[pol][0].GetNetCode()==ends[pol][1].GetNetCode()>0
pos=lambda p:complex(*[v/1e6 for v in p.GetPosition()]);p0,p1=map(pos,ends['P']);n0,n1=map(pos,ends['N']);m0,m1=(p0+n0)/2,(p1+n1)/2;d=(m1-m0)/abs(m1-m0);normal=d*1j
assert ((p0-n0)/normal).real*((p1-n1)/normal).real>0
b.BuildConnectivity();before=b.GetConnectivity().GetUnconnectedCount(False);vec=lambda z:k.VECTOR2I(round(z.real*1e6),round(z.imag*1e6));paths={}
for pol in ('P','N'):
 a,z=map(pos,ends[pol]);sign=1 if ((a-m0)/normal).real>0 else -1
 pts=[a,m0+d*0.85+normal*sign*.125,m1-d*.85+normal*sign*.125,z];paths[pol]=pts;net=ends[pol][0].GetNetCode()
 for q in [a,z]:
  v=k.PCB_VIA(b);v.SetViaType(k.VIATYPE_MICROVIA);v.SetLayerPair(k.F_Cu,k.In1_Cu);v.SetPosition(vec(q));v.SetWidth(200000);v.SetDrill(100000);v.SetNetCode(net);b.Add(v)
 for i,j in zip(pts,pts[1:]):
  t=k.PCB_TRACK(b);t.SetStart(vec(i));t.SetEnd(vec(j));t.SetLayer(k.In1_Cu);t.SetWidth(100000);t.SetNetCode(net);b.Add(t)
k.SaveBoard(str(dst),b);c=k.LoadBoard(str(dst));c.BuildConnectivity();after=c.GetConnectivity().GetUnconnectedCount(False);assert before-after==2
for pol in paths:
 segs=[t for t in c.GetTracks() if not isinstance(t,k.PCB_VIA) and t.GetNetname().endswith('DQS3'+pol)];assert len(segs)==3;print(pol,'length_mm',sum(t.GetLength() for t in segs)/1e6)
print('common_trunk_mm',abs(paths['P'][2]-paths['P'][1]),'design_edge_gap_mm',.15,'opens',before,after)
