import pcbnew as p,sys,json,os
from pathlib import Path
a={};b={};files=sys.argv[1:3];objs=[a,b]
for f,r in zip(files,objs):
 board=p.LoadBoard(f)
 for v in board.GetTracks():
  if isinstance(v,p.PCB_VIA):
   xy=v.GetPosition()
   r[v.m_Uuid.AsString()]=[xy.x,xy.y,v.TopLayer(),v.BottomLayer(),v.GetWidth(v.TopLayer()),v.GetDrillValue(),v.GetViaType(),v.GetNetCode()]
assert a==b,"native via property drift"
out={"nativeViaOrderEquivalent":True,"count":len(a)}
Path(sys.argv[3]).write_text(json.dumps(out,indent=2))
print(json.dumps(out),flush=True)
os._exit(0)
