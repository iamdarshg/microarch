import pcbnew as p,collections,hashlib,json,sys,os
from pathlib import Path
s=Path(sys.argv[1])
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def load(f):return json.loads(f.read_text(encoding="utf-8-sig"))
def native(file):
 b=p.LoadBoard(str(file));b.BuildConnectivity();c=b.GetConnectivity();r={}
 for t in b.GetTracks():
  uid=t.m_Uuid.AsString()
  if isinstance(t,p.PCB_VIA):
   ls=[t.TopLayer(),t.BottomLayer()];xy=t.GetPosition();r[uid]={"type":"via_dangling","geometry":[t.GetNetname(),xy.x,xy.y,*ls],"state":[bool(c.IsConnectedOnLayer(t,k)) for k in ls]}
  elif isinstance(t,p.PCB_TRACK):
   xy=p.VECTOR2I(0,0);d=bool(c.TestTrackEndpointDangling(t,False,xy)); a=t.GetStart();z=t.GetEnd();r[uid]={"type":"track_dangling","geometry":[t.GetNetname(),t.GetLayer(),a.x,a.y,z.x,z.y],"state":[not d],"marker_xy":[xy.x,xy.y] if d else None}
 return r
A=native(s/"filled-base.kicad_pcb");B=native(s/"filled-candidate.kicad_pcb")
assert set(A)<=set(B),"existing object removed"
regressions=[];improvements=[];changed=[]
for u,a in A.items():
 b=B[u];assert a["type"]==b["type"] and a["geometry"]==b["geometry"],"existing geometry mutated"
 if a!=b:
  changed.append(u)
  if any(x and not y for x,y in zip(a["state"],b["state"])) or (a["state"]==b["state"] and a.get("marker_xy")!=b.get("marker_xy")):regressions.append(u)
  elif any(not x and y for x,y in zip(a["state"],b["state"])):improvements.append(u)

newDangling=[u for u in set(B)-set(A) if not all(B[u]["state"])]
# strict exact-marker gate already independently PASS, no cap-only requirement

receipt=dict(allExistingObjects=len(A),newObjects=len(set(B)-set(A)),newFullyConnected=sum(all(B[u]["state"]) for u in set(B)-set(A)),improvements=improvements,regressions=regressions,newDangling=newDangling,baseSha=sha(s/"filled-base.kicad_pcb"),candidateSha=sha(s/"filled-candidate.kicad_pcb"));(s/"native-cumulative-receipt.json").write_text(json.dumps(receipt,indent=2));(s/"native-cumulative-states.json").write_text(json.dumps({"base":A,"candidate":B},indent=2));print(json.dumps({**receipt,"improvements":len(improvements),"regressions":len(regressions),"newDangling":len(newDangling)}),flush=True);os._exit(0 if not regressions and not newDangling else 1)

