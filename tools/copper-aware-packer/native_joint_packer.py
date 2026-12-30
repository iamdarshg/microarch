#!/usr/bin/python3
'''Copper-aware bounded joint placement for an existing civilian PCB.
Exact native footprint transformations, conservative body/pad envelopes and drill shadows,
canonical net names for retained traces, source-pad constraints, and pairwise electrical locality.
Read-only: outputs a candidate plan, never edits routed board. Native revalidation is mandatory.
'''
import argparse,collections,hashlib,json,math,pathlib
import numpy as np
import pcbnew as p
P=pathlib.Path;H=lambda x:hashlib.sha256(P(x).read_bytes()).hexdigest();U=lambda o:o.m_Uuid.AsString();xy=lambda q:np.array([q.x/1e6,q.y/1e6]);B=lambda bb:np.array([bb.GetLeft()/1e6,bb.GetTop()/1e6,bb.GetRight()/1e6,bb.GetBottom()/1e6]);S=lambda f:'B' if f.IsFlipped() else 'F';L=lambda s:p.B_Cu if s=='B' else p.F_Cu
G=.1

def union(boxes):
 boxes=np.array(boxes);return np.r_[boxes[:,:2].min(0),boxes[:,2:].max(0)]
def intersects(a,b,g=G):return bool(a[0]<b[2]+g and a[2]>b[0]-g and a[1]<b[3]+g and a[3]>b[1]-g)
def hits_grid(lo,hi,z,margin=G):return (lo[:,0]<z[2]+margin)&(hi[:,0]>z[0]-margin)&(lo[:,1]<z[3]+margin)&(hi[:,1]>z[1]-margin)
def envelope_parts(f):
 f.BuildCourtyardCaches();side=S(f);l=L(side);boxes=[]
 # Decompose physical body and land pattern into conservative rectangles rather
 # than blindly reserving the convex hull of a protruding connector land.
 court=f.GetCourtyard(p.B_CrtYd if side=='B' else p.F_CrtYd)
 boxes.append(B(court.BBox()))
 boxes += [B(q.GetEffectiveShape(l).BBox()) for q in f.Pads() if q.IsOnLayer(l)]
 return boxes

def envelope(f):return union(envelope_parts(f))
def padmap(f):return {q.GetNumber():q for q in f.Pads()}
def point(f,ref,pin):return xy(padmap(f[ref])[pin].GetPosition())
def place(f,side,rot,x,y):
 if S(f)!=side:f.Flip(f.GetPosition(),p.FLIP_DIRECTION_LEFT_RIGHT)
 f.SetOrientationDegrees(rot);f.SetPosition(p.VECTOR2I(round(x*1e6),round(y*1e6)))
def collect(board,refs,canonical,explicit_net_map=None):
 fixed=collections.defaultdict(list);copper=collections.defaultdict(list);drills=[];high_guard=collections.defaultdict(list);cnet={U(t):t.GetNetname() for t in canonical.GetTracks()};explicit_net_map=explicit_net_map or {};assert not set(cnet)&set(explicit_net_map);cnet.update(explicit_net_map)
 for f in board.GetFootprints():
  if f.GetReference() in refs:continue
  fixed[S(f)].extend((f.GetReference(),q) for q in envelope_parts(f))
  for q in f.Pads():
   for side in ('F','B'):
    l=L(side)
    if q.IsOnLayer(l):
     sh=q.GetEffectiveShape(l);bb=B(sh.BBox());copper[side].append((U(q),q.GetNetname(),sh,bb,'pad'))
   if q.GetDrillSize().x or q.GetDrillSize().y:
    # Both face occupancy must account for copper and hole, including opposite side of connector.
    boxes=[B(q.GetEffectiveShape(L(s)).BBox()) for s in ('F','B') if q.IsOnLayer(L(s))]
    if boxes:drills.append((f.GetReference(),union(boxes)))
 for t in board.GetTracks():
  assert U(t) in cnet,'unknown retained copper: must declare added-net identity in config';nt=cnet[U(t)]
  if U(t) in explicit_net_map:assert t.GetNetname()==nt,'added copper native net differs from explicitly approved identity'
  if not isinstance(t,p.PCB_VIA):
   cls=t.GetNetClassName();high=(('EMMC'in nt or 'DDR'in nt or 'MIPI'in nt or 'CSI_'in nt or 'DSI_'in nt or cls in ('USB','MIPI','DDR','RF50','RF900')) and not nt.startswith(('VCC','VDD','VTT','VDDA')))
   if high:
    for sd,l in [('F',p.In1_Cu),('B',p.In6_Cu)]:
     if t.IsOnLayer(l):high_guard[sd].append((U(t),B(t.GetEffectiveShape(l).BBox()),t.GetEffectiveShape(l)))
  for side in ('F','B'):
   if t.IsOnLayer(L(side)):
    sh=t.GetEffectiveShape(L(side));copper[side].append((U(t),nt,sh,B(sh.BBox()),'track'))
 return fixed,copper,drills,cnet,high_guard

def domain(board,fp,rule,anchors,fixed,copper,drills,high_guard,grid,bounds):
 original=xy(fp.GetPosition());sd0=S(fp);rot0=fp.GetOrientationDegrees();out=[];counts=collections.Counter()
 for sd in rule['sides']:
  for rot in rule['rotations']:
   place(fp,sd,rot,0,0);parts=envelope_parts(fp);box=union(parts);off={k:xy(q.GetPosition()) for k,q in padmap(fp).items()};lo=grid+box[:2];hi=grid+box[2:];legal=(lo[:,0]>=bounds[0]+.25)&(lo[:,1]>=bounds[1]+.25)&(hi[:,0]<=bounds[2]-.25)&(hi[:,1]<=bounds[3]-.25);dist=np.zeros(len(grid))
   for pin,target,maxmm in anchors:
    d=np.linalg.norm(grid+off[pin]-target,axis=1);legal &= d<=maxmm;dist+=d
   counts['source_and_edge']+=int(legal.sum())
   for _,bb in fixed[sd]:
    if not legal.any():break
    for z in parts:legal &= ~hits_grid(grid+z[:2],grid+z[2:],bb)
   for _,bb in drills:
    if not legal.any():break
    for z in parts:legal &= ~hits_grid(grid+z[:2],grid+z[2:],bb)
   ix=np.flatnonzero(legal);counts['body_pad_envelope_clear']+=len(ix)
   if not len(ix):continue
   roi=np.r_[lo[ix].min(0),hi[ix].max(0)];near=[o for o in copper[sd]if intersects(roi,o[3])];score=dist+.1*np.linalg.norm(grid-original,axis=1)
   for i in ix[np.argsort(score[ix],kind='stable')]:
    x,y=grid[i];place(fp,sd,rot,x,y);fail=False
    for q in fp.Pads():
     shape=q.GetEffectiveShape(L(sd));pb=B(shape.BBox())
     guard=rule.get('adjacent_reference_guard_mm',.4)
     if any(intersects(pb,ob,guard) and shape.Collide(other,p.FromMM(guard)) for _,ob,other in high_guard[sd]):
      fail=True;counts['adjacent_reference_precheck_reject']+=1;break
     for _,nt,other,ob,kind in near:
      # Other component pads are physical occupancy even on same net. Existing same-net tracks are not a new short.
      if kind=='track' and q.GetNetname()==nt:continue
      if intersects(pb,ob) and shape.Collide(other,p.FromMM(G)):fail=True;break
     if fail:break
    if fail:counts['physical_copper_reject']+=1;continue
    counts['native_clear']+=1;out.append({'ref':fp.GetReference(),'xy':[float(x),float(y)],'side':sd,'rotation':rot,'box':np.r_[lo[i],hi[i]].tolist(),'parts':[(z+np.array([x,y,x,y])).tolist()for z in parts],'pads':{k:xy(q.GetPosition()).tolist()for k,q in padmap(fp).items()},'score':float(score[i])})
 place(fp,sd0,rot0,*original);return sorted(out,key=lambda c:(c['score'],c['side'],c['rotation'],c['xy'])),dict(counts)

def solve_pair(a,b,pin_a,pin_b,limit):
 # Complete enumeration of the screened domains; pair electrical locality is a hard constraint.
 best=None;tested=0;valid=0
 for x in a:
  for y in b:
   tested+=1
   if x['side']==y['side'] and intersects(x['box'],y['box']) and any(intersects(q,w)for q in x['parts']for w in y['parts']):continue
   dist=math.dist(x['pads'][pin_a],y['pads'][pin_b]);
   if dist>limit:continue
   valid+=1;score=x['score']+y['score']+dist
   k=(score,tuple(x['xy']),tuple(y['xy']),x['side'],y['side'],x['rotation'],y['rotation'])
   if best is None or k<best[0]:best=(k,x,y,dist)
 return {'status':'solution'if best else 'no_pair_in_screened_domain','tested_pairs':tested,'valid_pairs':valid,'selected':[]if best is None else [best[1],best[2]],'pair_distance_mm':None if best is None else best[3]}
def solve_many(domains,pairs,width=64,per_state=96):
 """Deterministic MRV + bitmask forward checking. Bounded, no partial success."""
 import heapq
 names=sorted(domains);n=len(names)
 if any(not domains[k] for k in names):return {'status':'empty_domain','empty':[k for k in names if not domains[k]]}
 ds=[sorted(domains[k],key=lambda a:(a['score'],a['side'],a['rotation'],a['xy']))for k in names];pairmap={}
 for a,b,pa,pb,limit in pairs:
  pairmap[(a,b)]=(pa,pb,limit);pairmap[(b,a)]=(pb,pa,limit)
 def clash(a,b):
  if a['side']==b['side'] and intersects(a['box'],b['box']) and any(intersects(x,y)for x in a.get('parts',[a['box']])for y in b.get('parts',[b['box']])):return True
  pair=pairmap.get((a['ref'],b['ref']))
  return bool(pair and math.dist(a['pads'][pair[0]],b['pads'][pair[1]])>pair[2])
 cache={};states=[(0.,(),tuple((1<<len(d))-1 for d in ds))];pruned=truncated=0
 for depth in range(n):
  new=[]
  for score,assigned,masks in states:
   used={i for i,_ in assigned};i=min((j for j in range(n)if j not in used),key=lambda j:(masks[j].bit_count(),j));mask=masks[i];tested=0
   while mask and tested<per_state:
    low=mask&-mask;k=low.bit_length()-1;mask-=low;tested+=1;nm=list(masks);fail=False
    for j in range(n):
     if j==i or j in used:continue
     key=(i,k,j)
     if key not in cache:cache[key]=sum(1<<v for v,b in enumerate(ds[j])if not clash(ds[i][k],b))
     nm[j]&=cache[key]
     if not nm[j]:fail=True;break
    if fail:pruned+=1;continue
    new.append((score+ds[i][k]['score'],assigned+((i,k),),tuple(nm)))
   if mask:truncated+=mask.bit_count()
  if not new:return {'status':'bounded_no_joint_solution','depth':depth,'pruned':pruned,'per_state_truncated':truncated,'not_proof_of_global_infeasibility':True}
  if len(new)>width:truncated+=len(new)-width
  states=heapq.nsmallest(width,new)
 score,chosen,_=states[0];return {'status':'joint_solution','selected':[ds[i][k]for i,k in chosen],'score':score,'pruned':pruned,'bounded':True,'truncated':truncated}

def main():
 a=argparse.ArgumentParser();a.add_argument('board');a.add_argument('canonical');a.add_argument('config');a.add_argument('out');q=a.parse_args();config=json.load(open(q.config));assert H(q.board)==config['board_sha'] and H(q.canonical)==config['canonical_sha'];b=p.LoadBoard(q.board);c=p.LoadBoard(q.canonical);fs={f.GetReference():f for f in b.GetFootprints()};refs=set(config['rules']);fixed,copper,drills,cnet,high_guard=collect(b,refs,c,config.get('approved_added_net_map'));orig={r:{'xy':xy(fs[r].GetPosition()).tolist(),'side':S(fs[r]),'rotation':fs[r].GetOrientationDegrees()}for r in refs}
 # Fail closed if any moved pad has a true same-net direct retained copper attachment.
 for r in refs:
  f=fs[r];side=S(f)
  if any(pad.GetDrillSize().x or pad.GetDrillSize().y for pad in f.Pads()):raise ValueError(f'{r} has through-hole/drill geometry; only unconnected SMD relocation is supported')
  for pad in f.Pads():
   sh=pad.GetEffectiveShape(L(side));bb=B(sh.BBox())
   for uid,nt,o,ob,kind in copper[side]:
    if nt==pad.GetNetname() and intersects(bb,ob,0)and sh.Collide(o,0):raise ValueError(f'{r}.{pad.GetNumber()} has existing intended contact {uid}; explicit reconnection required')
 x0,y0,x1,y1=config['roi'];step=config['step'];x,y=np.meshgrid(np.arange(x0,x1+step/2,step),np.arange(y0,y1+step/2,step));grid=np.c_[x.ravel(),y.ravel()];dom={};stats={}
 for r,rule in config['rules'].items():
  anchors=[(v['pin'],point(fs,v['target_ref'],v['target_pin']),v['max_mm'])for v in rule['anchors']];dom[r],stats[r]=domain(b,fs[r],rule,anchors,fixed,copper,drills,high_guard,grid,config['bounds']);print(r,stats[r],flush=True)
 if 'pair' in config:
  pair=config['pair'];res=solve_pair(dom[pair[0]],dom[pair[1]],pair[2],pair[3],pair[4])
 else:res=solve_many(dom,config.get('pairs',[]),config.get('beam_width',64),config.get('per_state',96))
 res.update({'source_sha':H(q.board),'canonical_sha':H(q.canonical),'domain_stats':stats,'original':orig,'config':config,'no_board_mutation':True,'electrical_route_qualified':False});P(q.out).write_text(json.dumps(res,indent=2));print(json.dumps(res)[:1600],flush=True)
if __name__=='__main__':main()
