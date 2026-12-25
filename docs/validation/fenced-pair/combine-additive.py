from pathlib import Path
import sys,re,hashlib,json
base=Path(sys.argv[1]);out=Path(sys.argv[2]);args=sys.argv[3:];assert len(args)%3==0
B=base.read_bytes();end=lambda x:b")\r\n" if x.endswith(b")\r\n") else b")\n";f=end(B);assert B.endswith(f)
deltas=[];seen=set();receipts=[]
for i in range(0,len(args),3):
 q=args[i].upper();a=Path(args[i+1]);c=Path(args[i+2]);assert q in ("NE","NW","SE","SW")
 A=a.read_bytes();C=c.read_bytes();e=end(A);assert C.startswith(A[:-len(e)]) and C.endswith(e)
 d=C[len(A)-len(e):-len(e)]
 tok=re.findall(rb'"(?:\\.|[^"\\])*"|[()]|[^()\s]+',d);lev=0;k=[]
 for j,t in enumerate(tok):
  if t==b"(":
   if lev==0:k.append(tok[j+1])
   lev+=1
  elif t==b")":lev-=1;assert lev>=0
 assert lev==0 and k and all(x in (b"segment",b"via") for x in k)
 xy=[(float(x),float(y)) for x,y in re.findall(rb"\((?:start|end|at)\s+([+-]?[0-9.]+)\s+([+-]?[0-9.]+)\)",d)]
 assert len(xy)>=len(k) and all((0<=x<21 if q[1]=="W" else 21<x<=42) and (0<=y<21 if q[0]=="N" else 21<y<=42) for x,y in xy)
 ids=re.findall(rb"\(uuid\s+[\"']?([0-9a-f-]{36})",d,re.I)
 assert len(ids)==len(k) and len(set(ids))==len(ids) and all(j not in B and j not in seen for j in ids);seen.update(ids)
 if f==b")\n":d=d.replace(b"\r\n",b"\n")
 deltas.append(d);receipts.append({"quadrant":q,"records":len(k),"bytes":len(d),"workerCandidateSHA":hashlib.sha256(C).hexdigest()})
out.write_bytes(B[:-len(f)]+b"".join(deltas)+f)
print(json.dumps({"parts":receipts,"candidateSHA":hashlib.sha256(out.read_bytes()).hexdigest()}))
