import collections,json,hashlib,sys
from pathlib import Path
helper=Path(sys.argv[1]);raw=Path(sys.argv[u:=2]);filled=Path(sys.argv[3])
exec(helper.read_text(encoding="utf-8-sig").split("a,b=map(read,sys.argv[1:])")[0])
A=groups(read(raw));B=groups(read(filled))
assert all(A[k]==B[k] for k in A.keys()|B.keys() if k!="via"),"non-via semantic drift"
removed=[json.loads(x) for x in (A["via"]-B["via"]).elements()];added=[json.loads(x) for x in (B["via"]-A["via"]).elements()]
def uid(v):return next(f[1] for f in v if isinstance(f,list) and f[0]=="uuid")
a={uid(v):v for v in removed};b={uid(v):v for v in added}
assert a and set(a)==set(b) and len(a)==len(removed)==len(added)
for u,v in a.items():
 w=b[u];m=next(f for f in v if isinstance(f,list) and f[0]=="layers");n=next(f for f in w if isinstance(f,list) and f[0]=="layers")
 assert len(m)==len(n)==3 and m[1:]==n[:0:-1] and v[:v.index(m)]+v[v.index(m)+1:]==w[:w.index(n)]+w[w.index(n)+1:],"not only endpoint order"
out={"orderOnly":True,"changedViaUUIDs":list(a),"rawSha":hashlib.sha256(raw.read_bytes()).hexdigest(),"filledSha":hashlib.sha256(filled.read_bytes()).hexdigest()}
(raw.parent/"via-order-semantic-receipt.json").write_text(json.dumps(out,indent=2));print(json.dumps(out))
