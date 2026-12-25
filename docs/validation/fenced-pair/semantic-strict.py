import re,collections,hashlib,json,sys
from pathlib import Path
tok=re.compile(r'"(?:\\.|[^"\\])*"|[()]|[^()\s]+')
def read(path):
    stack=[]; root=None
    for t in tok.findall(Path(path).read_text(encoding="utf-8-sig")):
        if t=="(":
            v=[]
            if stack:stack[-1].append(v)
            else:root=v
            stack.append(v)
        elif t==")":stack.pop()
        else:stack[-1].append(t)
    assert not stack and root and root[0]=="kicad_pcb"
    return root
def canonical(x,zone=False):
    if not isinstance(x,list):
        import decimal
        if re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)",x):
            return str(decimal.Decimal(x).normalize())
        if x.startswith(chr(34)) and x.endswith(chr(34)):
            try:return json.loads(x)
            except Exception:return x
        return x
    z=zone or (x and x[0]=="zone")
    if z and x and x[0] in ("filled_polygon","fill_segments"): return None
    return [r for a in x if (r:=canonical(a,z)) is not None]
def groups(root):
    d=collections.defaultdict(collections.Counter)
    for x in root[1:]:
        if isinstance(x,list) and x:
            y=canonical(x); d[x[0]][json.dumps(y,separators=(",",":"),ensure_ascii=True)]+=1
    return d
a,b=map(read,sys.argv[1:])
A,B=groups(a),groups(b)
diff={}
for k in sorted(A.keys()|B.keys()):
    if A[k]!=B[k]: diff[k]={"removed":sum((A[k]-B[k]).values()),"added":sum((B[k]-A[k]).values())}
print(json.dumps({"differencesExcludingGeneratedZoneFill":diff,"rawGroups":{k:sum(A[k].values()) for k in A},"filledGroups":{k:sum(B[k].values()) for k in B}}))


if diff: sys.exit(1)

