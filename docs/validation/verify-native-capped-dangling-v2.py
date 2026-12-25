import pcbnew as p,collections,hashlib,json,sys,os
from pathlib import Path
s=Path(sys.argv[1]); prior=Path(sys.argv[2]); n=int(sys.argv[3])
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
assert not regressions,regressions
assert all(all(B[u]["state"]) for u in set(B)-set(A)),"new dangling object"
assert improvements,"no actual native dangling improvement"
marker=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"))
old=load(prior)["violations"];baseline=load(s/"filled-base.json")["violations"];candidate=load(s/"filled-candidate.json")["violations"]
r=collections.Counter(map(marker,old));a=collections.Counter(map(marker,baseline));b=collections.Counter(map(marker,candidate))
assert a==r,"refill baseline marker identities differ"
types=collections.Counter(v["type"] for v in baseline);ctypes=collections.Counter(v["type"] for v in candidate)
new=list((b-a).elements());gone=list((a-b).elements())
assert new,"strict gate should pass instead"
for m in new:
 v=json.loads(m);typ=v["type"];assert typ in ("track_dangling","via_dangling") and v["severity"]=="warning" and types[typ]==ctypes[typ]==199,"new marker not capped dangling"
 assert len(v["items"])==1,"ambiguous new marker";u=v["items"][0]["uuid"]
 assert u in A and u in B and A[u]==B[u] and A[u]["type"]==typ and not all(A[u]["state"]),"new marker not identical pre-existing dangling"
for m in gone:
 v=json.loads(m);typ=v["type"];assert v["severity"]=="warning","unexplained removed marker"; assert typ in ("track_dangling","via_dangling","isolated_copper"),"unexplained removed marker"
 if typ=="isolated_copper": assert ctypes[typ]<types[typ],"isolated copper total failed to decrease"; continue
 assert len(v["items"])==1 and v["items"][0]["uuid"] in A,"unknown removed marker"
counts=load(s/"counts.json");assert counts["base"]==n and counts["candidate"]<n
receipt={"capGate":True,"nativePrior":n,"nativeAfter":counts["candidate"],"priorFindings":len(old),"candidateFindings":len(candidate),"candidateSha":sha(s/"filled-candidate.kicad_pcb"),"candidateReportSha":sha(s/"filled-candidate.json"),"allExistingObjects":len(A),"newObjects":len(set(B)-set(A)),"improvedIds":improvements,"nativeRegressionCount":0,"markerChanges":{"new":[json.loads(x) for x in new],"gone":[json.loads(x) for x in gone]}}
(s/"cap-native-states.json").write_text(json.dumps({"baseline":A,"candidate":B},indent=2))
(s/"cap-validation-receipt.json").write_text(json.dumps(receipt,indent=2))
print(json.dumps({k:v for k,v in receipt.items() if k!="markerChanges"}),flush=True);os._exit(0)

